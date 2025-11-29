from datetime import datetime, timedelta
import math
from typing import List, Dict
from uuid import UUID

import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.sql import text

from app.models.entity import Book, BookEmbedding, EventStore, InteractionScore



###########################################
# SCORE CALCULATION (keep as-is)
###########################################
def calculate_score(events: List[EventStore]) -> float:
    total = 0.0
    now = datetime.now()

    for event in events:
        base = 0

        if event.action == "add_to_favorite":
            base = 10
        elif event.action == "remove_from_favorite":
            base = -5
        elif event.action == "add_to_bookshelf":
            st = event.payload['status']
            if st == "read":
                base = 9
            elif st == "currently_reading":
                base = 8
            elif st == "want_to_read":
                base = 5
        elif event.action == "remove_from_bookshelf":
            base = -5
        elif event.action == "dwell":
            d = event.payload['dwell_seconds'] or int(0)
            if d > 300:
                base = 3
            elif d > 60:
                base = 1
        elif event.action == "click_on_book":
            base = 1
        now = datetime.utcnow()
        created = event.created_at
        if created.tzinfo:
            created = created.replace(tzinfo=None)

        age_days = (now - created).total_seconds() / 86400
        print("age_days: ", age_days)
        decay = math.pow(0.9, age_days / 30)

        total += base * decay

    return total


###########################################
# ORM: GET RECENT EVENTS
###########################################
def get_recent_events(session: Session, days: int) -> list[EventStore]:
    cutoff = datetime.now() - timedelta(days=days)
    return session.execute(
        select(EventStore)
        .where(EventStore.created_at > cutoff)
    ).scalars().all()


###########################################
# ORM UPSERT SCORES
###########################################
def bulk_upsert_scores(session: Session, rows: list[tuple]):
    sql =  text("""
        INSERT INTO interaction_scores (user_id, book_id, score, updated_at)
        VALUES (:user_id, :book_id, :score, :updated_at)
        ON CONFLICT (user_id, book_id)
        DO UPDATE SET
            score = EXCLUDED.score,
            updated_at = EXCLUDED.updated_at;
    """)
    for user_id, book_id, score, ts in rows:
        session.execute(sql, {
            "user_id": user_id,
            "book_id": book_id,
            "score": score,
            "updated_at": ts
        })

    session.commit()


###########################################
# BATCH JOB (ORM)
###########################################
def batch_update_scores(session: Session):
    print("batch_update_scores")
    events = get_recent_events(session, 90)
    print("length of events: ", len(events))
    grouped: Dict[str, Dict[str, List[EventStore]]] = {}

    for evt in events:
        uid = evt.source
        bid = evt.payload['book_id']

        grouped.setdefault(uid, {}).setdefault(bid, []).append(evt)

    rows = []

    now = datetime.now()

    for uid, books in grouped.items():
        for bid, evlist in books.items():
            score = calculate_score(evlist)
            rows.append((uid, bid, score, now))

    bulk_upsert_scores(session, rows)


def get_recent_events_for_user(session: Session, user_id: UUID):
    return session.execute(
        select(EventStore)
        .where(EventStore.source == user_id)
        .order_by(EventStore.created_at.desc())
    ).scalars().all()
    
def batch_update_scores_for_user(session: Session, user_id: UUID):
    events = get_recent_events_for_user(session, user_id)
    grouped: Dict[str, List[EventStore]] = {}  # ✅ Chỉ cần 1 level vì đã biết user_id
    
    for evt in events:
        bid = evt.payload['book_id']
        grouped.setdefault(bid, []).append(evt)
    
    rows = []
    now = datetime.now()
    
    for bid, evlist in grouped.items():
        score = calculate_score(evlist)
        rows.append((user_id, bid, score, now))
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


# tính theo weighted average numpy
def weighted_average_embedding(
    embeddings: list[BookEmbedding],
    scores: list[float] 
) -> list[float]:
    if not embeddings or not scores:
        return []
    
    vectors = [np.array(x.embedding) for x in embeddings]
    weights = np.array(scores)
    
    weights = weights / weights.sum()
    

    weighted_vec = np.average(vectors, axis=0, weights=weights)
    
    return weighted_vec.tolist()


# tính theo mean numpy
def average_embedding(embeddings: list[BookEmbedding]) -> list[float]:

    if not embeddings:
        return []

    vectors = [np.array(x.embedding) for x in embeddings]

    return np.mean(vectors, axis=0).tolist()


def get_similar_books(session: Session, embedding: list[float], limit: int = 10) -> list[Book]:
    query = (
        select(BookEmbedding.isbn13)
        .order_by(BookEmbedding.embedding.cosine_distance(embedding))
        .limit(limit)
    )
    books =  session.execute(query).scalars().all()
    book_ids = [b for b in books]
    print("book_ids: ", book_ids)
    res= session.execute(
        select(Book)
        .where(Book.isbn13.in_(book_ids))
    ).scalars().all()
    return [book_to_dict(b) for b in res]
def book_to_dict(book: Book) -> dict:
    return {
        "isbn13": book.isbn13,
        "title": book.title,
        "authors": book.authors,
        "thumbnail": book.thumbnail,
        "categories": book.categories,
        "average_rating": book.average_rating,
    }

