#!/usr/bin/env python3
import os
import sys

# Add the parent directory to sys.path
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

from db.create_ratings import create_ratings_table, sync_implicit_ratings
from db.create_book_features import create_book_features_table, extract_and_store_book_features
from db.create_similarity_matrices import (
    create_similarity_matrices_table,
    compute_item_similarity_matrix,
    compute_user_similarity_matrix
)

def setup_recommendation_tables():
    """
    Set up all tables needed for recommendation systems.
    """
    print("\n=== Setting up Rating System Tables ===\n")
    
    # Step 1: Create ratings table
    print("\n-- Creating Ratings Table --\n")
    ratings_success = create_ratings_table()
    
    if ratings_success:
        # Step 2: Sync implicit ratings
        print("\n-- Syncing Implicit Ratings --\n")
        sync_implicit_ratings()
    
    # Step 3: Create book features table
    print("\n-- Creating Book Features Table --\n")
    features_success = create_book_features_table()
    
    if features_success:
        # Step 4: Extract and store book features
        print("\n-- Extracting and Storing Book Features --\n")
        extract_and_store_book_features()
    
    # Step 5: Create similarity matrices tables
    print("\n-- Creating Similarity Matrices Tables --\n")
    matrices_success = create_similarity_matrices_table()
    
    # Check if we have ratings data before computing similarity matrices
    import psycopg
    from dotenv import load_dotenv
    import os
    
    # Load environment variables if not already loaded
    load_dotenv()
    
    # Database configuration
    DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
    DB_NAME = os.getenv("DB_NAME", "postgres")
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASS = os.getenv("DB_PASS")
    DB_PORT = os.getenv("DB_PORT", "5432")
    
    try:
        conn = psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT
        )
        
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM ratings")
            ratings_count = cur.fetchone()[0]
            
        has_ratings_data = ratings_count > 0
        
        if not has_ratings_data:
            print("\n⚠️ No ratings data found in the database.")
            print("Similarity matrices will be empty until users provide ratings.")
            print("You can add sample ratings data for testing purposes.")
        
        conn.close()
    except Exception as e:
        print(f"\n❌ Error checking ratings data: {e}")
        has_ratings_data = False
    
    if matrices_success and ratings_success and has_ratings_data:
        # Step 6: Compute item similarity matrix
        print("\n-- Computing Item Similarity Matrix --\n")
        compute_item_similarity_matrix()
        
        # Step 7: Compute user similarity matrix
        print("\n-- Computing User Similarity Matrix --\n")
        compute_user_similarity_matrix()
    elif matrices_success and ratings_success:
        print("\n⏭️ Skipping similarity matrix computation due to insufficient data.")
        print("Run these functions manually after adding ratings data:")
        print("  - from db.create_similarity_matrices import compute_item_similarity_matrix")
        print("  - from db.create_similarity_matrices import compute_user_similarity_matrix")
        print("  - compute_item_similarity_matrix()")
        print("  - compute_user_similarity_matrix()")
    
    print("\n=== Setup Complete ===\n")

if __name__ == "__main__":
    setup_recommendation_tables()