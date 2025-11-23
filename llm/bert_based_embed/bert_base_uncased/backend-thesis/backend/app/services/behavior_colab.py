import pandas as pd
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Dict, Tuple
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import insert, select, and_
from datetime import datetime

from app.models.entity import InteractionScore, UserSimilarityBehavior

#BUILD USER-ITEM MATRIX
def build_user_item_matrix(session: Session, min_score: float = 3.0):

    interactions = session.execute(
        select(InteractionScore)
        .where(InteractionScore.score >= min_score)
    ).scalars().all()
    
    if not interactions:
        return None, None, None, None
    
    # Convert sang DataFrame
    data = [
        {
            'user_id': str(i.user_id),
            'book_id': str(i.book_id),
            'score': i.score
        }
        for i in interactions
    ]
    
    df = pd.DataFrame(data)
    
    print(f"Total interactions: {len(df)}")
    print(f"Unique users: {df['user_id'].nunique()}")
    print(f"Unique books: {df['book_id'].nunique()}")
    
    # Tạo mapping indices
    user_ids = df['user_id'].unique()
    book_ids = df['book_id'].unique()
    
    user_to_idx = {uid: idx for idx, uid in enumerate(user_ids)}
    book_to_idx = {bid: idx for idx, bid in enumerate(book_ids)}
    
    # Reverse mappings
    idx_to_user = {idx: uid for uid, idx in user_to_idx.items()}
    idx_to_book = {idx: bid for bid, idx in book_to_idx.items()}
    
    # Build sparse matrix
    user_indices = df['user_id'].map(user_to_idx).values
    book_indices = df['book_id'].map(book_to_idx).values
    scores = df['score'].values
    
    matrix = csr_matrix(
        (scores, (user_indices, book_indices)),
        shape=(len(user_ids), len(book_ids))
    )
    
    return df, user_to_idx, book_to_idx, idx_to_user, idx_to_book, matrix


#CALCULATE USER SIMILARITY
def calculate_user_similarity(matrix: csr_matrix, top_k: int = 50): # todo: fix cold start issue
 
    
    print("Calculating user similarity matrix...")
    
    # Cosine similarity giữa users (rows)
    # Normalize rows trước để tính cosine nhanh hơn
    from sklearn.preprocessing import normalize
    
    normalized_matrix = normalize(matrix, norm='l2', axis=1)
    similarity_matrix = normalized_matrix @ normalized_matrix.T
    
    # Convert to dense array (nếu số users không quá lớn)
    # Nếu quá lớn thì giữ sparse và xử lý từng user
    similarity_array = similarity_matrix.toarray()
    
    # Set diagonal = 0 (user không similar với chính mình)
    np.fill_diagonal(similarity_array, 0)
    
    # Optional: Chỉ giữ top K similar users
    if top_k:
        similarity_array = keep_top_k_per_row(similarity_array, top_k)
    
    return similarity_array


def keep_top_k_per_row(matrix: np.ndarray, k: int) -> np.ndarray:
    """
    Với mỗi row, chỉ giữ top K values cao nhất, set rest = 0
    """
    result = np.zeros_like(matrix)
    
    for i in range(matrix.shape[0]):
        row = matrix[i]
        # Lấy indices của top K values
        top_indices = np.argpartition(row, -k)[-k:]
        result[i, top_indices] = row[top_indices]
    
    return result

def get_similar_users_from_db(
    session: Session,
    user_id: UUID,
    top_k: int = 20
) -> List[Tuple[UUID, float]]:
    results_1 = session.execute(
        select(UserSimilarityBehavior.user_id_2, UserSimilarityBehavior.similarity_score)
        .where(UserSimilarityBehavior.user_id_1 == user_id)
        .order_by(UserSimilarityBehavior.similarity_score.desc())
        .limit(top_k)
    ).all()
    
    results_2 = session.execute(
        select(UserSimilarityBehavior.user_id_1, UserSimilarityBehavior.similarity_score)
        .where(UserSimilarityBehavior.user_id_2 == user_id)
        .order_by(UserSimilarityBehavior.similarity_score.desc())
        .limit(top_k)
    ).all()
    
    all_results = [(uid, score) for uid, score in results_1] + \
                  [(uid, score) for uid, score in results_2]
    
    all_results.sort(key=lambda x: x[1], reverse=True)
    
    return all_results[:top_k]

# AGGREGATE RECOMMENDATIONS
def get_books_from_similar_users(
    session: Session,
    similar_users: List[Tuple[UUID, float]],
    target_user_id: UUID,
    min_score: float = 5.0
) -> List[Tuple[str, float]]:

    if not similar_users:
        return []
    
    # Lấy sách mà target user đã tương tác (để exclude)
    target_books = session.execute(
        select(InteractionScore.book_id)
        .where(InteractionScore.user_id == target_user_id)
    ).scalars().all()
    
    target_books_set = set(str(b) for b in target_books)
    
    # Aggregate scores từ similar users
    book_scores: Dict[str, float] = {}
    
    similar_user_ids = [uid for uid, _ in similar_users]
    
    # Lấy interactions của similar users
    interactions = session.execute(
        select(InteractionScore)
        .where(
            and_(
                InteractionScore.user_id.in_(similar_user_ids),
                InteractionScore.score >= min_score
            )
        )
    ).scalars().all()
    
    # Build user similarity lookup
    user_sim_map = {uid: sim for uid, sim in similar_users}
    
    # Weighted aggregation
    for interaction in interactions:
        book_id = str(interaction.book_id)
        
        # Skip sách target user đã có
        if book_id in target_books_set:
            continue
        
        user_id = interaction.user_id
        user_similarity = user_sim_map.get(user_id, 0)
        
        # Weighted score = interaction_score * user_similarity
        weighted_score = interaction.score * user_similarity
        
        book_scores[book_id] = book_scores.get(book_id, 0) + weighted_score
    
    # Sort by score
    sorted_books = sorted(book_scores.items(), key=lambda x: x[1], reverse=True)
    
    return sorted_books

# chạy hằng ngày
def batch_update_user_similarity(session: Session):
   
    
    print("=" * 50)
    print("BATCH UPDATE USER SIMILARITY")
    print("=" * 50)
    
    # 1. Build user-item matrix
    df, user_to_idx, book_to_idx, idx_to_user, idx_to_book, matrix = \
        build_user_item_matrix(session, min_score=3.0)
    
    if matrix is None:
        print("No data to build matrix")
        return
    
    # 2. Calculate similarity
    similarity_matrix = calculate_user_similarity(matrix, top_k=50)
    
    # 3. Persist to database
    persist_user_similarity(
        session,
        similarity_matrix,
        idx_to_user,
        min_similarity=0.1
    )
    
    print("User similarity update completed!")

def persist_user_similarity(
    session: Session,
    similarity_matrix: np.ndarray,
    idx_to_user: Dict[int, str],
    min_similarity: float = 0.1
):
    """
    Lưu user similarity vào database
    
    Args:
        similarity_matrix: (n_users x n_users) similarity scores
        idx_to_user: Mapping from matrix index to user_id
        min_similarity: Chỉ lưu pairs có similarity >= threshold
    """
    
    print("Persisting user similarity to database...")
    
    rows = []
    n_users = similarity_matrix.shape[0]
    
    for i in range(n_users):
        for j in range(i + 1, n_users):  # Chỉ lưu upper triangle (tránh duplicate)
            sim = similarity_matrix[i, j]
            
            if sim >= min_similarity:
                user_id_1 = UUID(idx_to_user[i])
                user_id_2 = UUID(idx_to_user[j])
                
                rows.append(
                    UserSimilarityBehavior(
                        user_id_1=min(user_id_1, user_id_2),  # Ensure user_id_1 < user_id_2
                        user_id_2=max(user_id_1, user_id_2),
                        similarity_score=float(sim),
                        updated_at=datetime.now()
                    )
                )
    
    print(f"Total similarity pairs: {len(rows)}")
    
    # Batch insert
    if rows:
        # Delete old similarities
        session.query(UserSimilarityBehavior).delete()
        
        # Insert new
        session.bulk_save_objects(rows)
        session.commit()
    
    print("User similarity saved!")