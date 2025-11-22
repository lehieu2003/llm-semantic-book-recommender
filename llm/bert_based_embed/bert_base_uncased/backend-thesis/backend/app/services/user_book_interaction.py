import datetime
import math
from typing import List, Dict
from uuid import UUID

import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models.entity import Book, BookEmbedding, EventStore, InteractionScore



###########################################
# SCORE CALCULATION (keep as-is)
###########################################
def calculate_score(events: List[EventStore]) -> float:
    total = 0.0
    now = datetime.datetime.now()

    for event in events:
        base = 0

        if event.action == "add_to_favorite":
            base = 10
        elif event.action == "remove_from_favorite":
            base = -5
        elif event.action == "add_to_bookshelf":
            st = event.payload.status
            if st == "read":
                base = 9
            elif st == "currently_reading":
                base = 8
            elif st == "want_to_read":
                base = 5
        elif event.action == "remove_from_bookshelf":
            base = -5
        elif event.action == "dwell":
            d = event.payload.dwell_seconds or 0
            if d > 300:
                base = 3
            elif d > 60:
                base = 1
        elif event.action == "click_on_book":
            base = 1

        age_days = (now - event.created_at).total_seconds() / 86400
        decay = math.pow(0.9, age_days / 30)

        total += base * decay

    return total


###########################################
# ORM: GET RECENT EVENTS
###########################################
def get_recent_events(session: Session, days: int) -> list[EventStore]:
    cutoff = datetime.datetime.now() - datetime.timedelta(days=days)
    return session.execute(
        select(EventStore)
        .where(EventStore.created_at > cutoff)
    ).scalars().all()


###########################################
# ORM UPSERT SCORES
###########################################
def bulk_upsert_scores(session: Session, rows: list[tuple]):
    """
    rows = [(user_id, book_id, score, updated_at), ...]
    """

    for user_id, book_id, score, ts in rows:
        session.merge(
            InteractionScore(
                user_id=user_id,
                book_id=book_id,
                score=score,
                updated_at=ts
            )
        )

    session.commit()


###########################################
# BATCH JOB (ORM)
###########################################
def batch_update_scores(session: Session):

    events = get_recent_events(session, 90)

    grouped: Dict[str, Dict[str, List[EventStore]]] = {}

    for evt in events:
        uid = evt.user_id
        bid = evt.payload.book_id

        grouped.setdefault(uid, {}).setdefault(bid, []).append(evt)

    rows = []

    now = datetime.datetime.now()

    for uid, books in grouped.items():
        for bid, evlist in books.items():
            score = calculate_score(evlist)
            rows.append((uid, bid, score, now))

    bulk_upsert_scores(session, rows)


def get_recent_events_for_user(session: Session, user_id: UUID):
    return session.execute(
        select(EventStore)
        .where(EventStore.user_id == user_id)
        .order_by(EventStore.created_at.desc())
    ).scalars().all()
def batch_update_scores_for_user(session: Session, user_id: UUID):
    events = get_recent_events_for_user(session, user_id)
    grouped: Dict[str, Dict[str, List[EventStore]]] = {}
    for evt in events:
        bid = evt.payload.book_id
        grouped.setdefault(uid, {}).setdefault(bid, []).append(evt)
    rows = []
    now = datetime.datetime.now()
    for uid, books in grouped.items():
        for bid, evlist in books.items():
            score = calculate_score(evlist)
            rows.append((uid, bid, score, now))
    bulk_upsert_scores(session, rows)



###########################################
# ORM: top books by interaction score
###########################################
def get_top_books_for_user(session: Session, user_id: UUID, limit: int = 10):
    return session.execute(
        select(InteractionScore)
        .where(InteractionScore.user_id == user_id)
        .order_by(InteractionScore.score.desc())
        .limit(limit)
    ).scalars().all()


###########################################
# ORM: get embeddings for top books
###########################################
def get_top_books_for_user_with_embedding(session: Session, user_id: UUID, limit: int = 10):

    top_books = get_top_books_for_user(session, user_id, limit)

    if not top_books:
        return []

    ids = [b.book_id for b in top_books]

    return session.execute(
        select(BookEmbedding)
        .where(BookEmbedding.isbn13.in_(ids))
    ).scalars().all()


###########################################
# AVERAGE EMBEDDING
###########################################
def average_embedding(embeddings: list[BookEmbedding]) -> list[float]:

    if not embeddings:
        return []

    vectors = [np.array(x.embedding) for x in embeddings]

    return np.mean(vectors, axis=0).tolist()


def get_similar_books(session: Session, embedding: list[float], limit: int = 10) -> list[Book]:
    query = (
        select(BookEmbedding.isbn13, BookEmbedding.embedding.cosine_distance(embedding).label('distance'))
        .order_by(BookEmbedding.embedding.cosine_distance(embedding))
        .limit(limit)
    )
    books =  session.execute(query).scalars().all()
    book_ids = [b.isbn13 for b in books]
    return session.execute(
        select(Book)
        .where(Book.isbn13.in_(book_ids))
    ).scalars().all()