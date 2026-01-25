from datetime import datetime, timedelta
import math
from typing import List, Dict
from uuid import UUID
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.sql import text
from app.models.entity import Book, BookEmbedding, EventStore, InteractionScore
from app.services.bm25_scoring import get_bm25_scorer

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
            base = -10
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
            if d > 180:
                base = 3
            elif d > 60:
                base = 2
        elif event.action == "click_on_book":
            base = 1
        now = datetime.utcnow()
        created = event.created_at
        if created.tzinfo:
            created = created.replace(tzinfo=None)

        age_days = (now - created).total_seconds() / 86400
        decay = math.pow(0.9, age_days / 30)

        total += base * decay
        print(f"Event: {event.action}, Base: {base}, Age (days): {age_days:.2f}, Decay: {decay:.4f}, Total so far: {total:.4f}")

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


###########################################
# BM25 ENHANCED BATCH UPDATE
###########################################
def batch_update_scores_with_bm25(session: Session):
    """
    Enhanced batch update using BM25 scoring for better recommendation diversity
    """
    print("batch_update_scores_with_bm25")
    bm25_scorer = get_bm25_scorer()
    
    # Get BM25 scores for all interactions
    bm25_scores = bm25_scorer.batch_calculate_bm25_scores(session)
    print(f"Calculated BM25 scores for {len(bm25_scores)} interactions")
    
    rows = []
    now = datetime.now()
    
    for user_id, book_id, bm25_score, _ in bm25_scores:
        # Scale BM25 score to a reasonable range (0-100)
        scaled_score = min(bm25_score * 10, 100.0)  # Adjust multiplier as needed
        rows.append((user_id, book_id, scaled_score, now))
    
    if rows:
        bulk_upsert_scores(session, rows)
        print(f"Updated {len(rows)} interaction scores with BM25 weighting")


def batch_update_scores_for_user_with_bm25(session: Session, user_id: UUID):
    """
    Enhanced single user batch update using BM25 scoring
    """
    print(f"batch_update_scores_for_user_with_bm25: {user_id}")
    user_id = str(user_id)
    events = get_recent_events_for_user(session, user_id)
    
    if not events:
        print("No recent events found for user")
        return
    
    # Group events by book
    grouped: Dict[str, List[EventStore]] = {}
    for evt in events:
        book_id = evt.payload.get('book_id')
        if book_id:
            book_id_str = str(book_id)
            if book_id_str not in grouped:
                grouped[book_id_str] = []
            grouped[book_id_str].append(evt)
    
    # Calculate base interaction scores
    base_scores = {}
    for book_id, book_events in grouped.items():
        base_scores[book_id] = calculate_score(book_events)
    
    # Get BM25 scorer and calculate enhanced scores
    bm25_scorer = get_bm25_scorer()
    user_counts, avg_interactions = bm25_scorer.calculate_user_interaction_stats(session)
    book_counts, total_users = bm25_scorer.calculate_book_popularity_stats(session)
    
    user_id_str = str(user_id)
    user_interaction_count = user_counts.get(user_id_str, 1)
    
    rows = []
    now = datetime.now()
    
    for book_id, base_score in base_scores.items():
        book_user_count = book_counts.get(book_id, 1)
        
        # Calculate BM25 weight for this interaction
        bm25_score = bm25_scorer.calculate_bm25_weight(
            base_score,
            user_interaction_count,
            avg_interactions,
            book_user_count,
            total_users
        )
        
        # Scale to reasonable range
        final_score = min(bm25_score * 10, 100.0)
        rows.append((user_id_str, book_id, final_score, now))
    
    if rows:
        bulk_upsert_scores(session, rows)
        print(f"Updated {len(rows)} scores for user {user_id} with BM25 weighting")


def get_recent_events_for_user(session: Session, user_id: UUID):
    return session.execute(
        select(EventStore)
        .where(EventStore.source == user_id)
        .order_by(EventStore.created_at.desc())
    ).scalars().all()
    
def batch_update_scores_for_user(session: Session, user_id: UUID):
    events = get_recent_events_for_user(session, user_id)
    grouped: Dict[str, List[EventStore]] = {}
    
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
def get_top_books_for_user(session: Session, user_id: UUID, limit: int = 10, min_score: float = 0.0):
    return session.execute(
        select(InteractionScore)
        .where(InteractionScore.user_id == user_id)
        .where(InteractionScore.score >= min_score)
        .order_by(InteractionScore.score.desc())
        .limit(limit)
    ).scalars().all()


###########################################
# ORM: get embeddings for top books
###########################################
def get_top_books_for_user_with_embedding(session: Session, user_id: UUID, limit: int = 10, min_score: float = 0.0):

    top_books = get_top_books_for_user(session, user_id, limit, min_score)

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

