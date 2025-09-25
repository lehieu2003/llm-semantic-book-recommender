import os
import time
import psycopg
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer
from langchain_text_splitters import CharacterTextSplitter
from langchain.schema import Document
import numpy as np

# Load environment variables
load_dotenv()

# --- Configuration ---
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "YOUR_SUPABASE_PASSWORD")
DB_PORT = os.getenv("DB_PORT", "5432")

# BERT model configuration
BERT_MODEL_NAME = "all-mpnet-base-v2"  # High-quality sentence transformer model
EMBEDDING_DIM = 768  # Dimension for all-mpnet-base-v2

CHUNK_SIZE = 700
CHUNK_OVERLAP = 50

BATCH_SIZE = 32  # Process embeddings in batches for efficiency
PROCESSING_DELAY = 0.1

# --- Database Functions ---
def get_db_connection():
    try:
        print("🔌 Connecting to database...")
        conn = psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT,
            connect_timeout=30  # Add timeout
        )
        print("✅ Database connection successful.")
        return conn
    except psycopg.OperationalError as e:
        print(f"❌ Database connection error: {e}")
        raise

def create_book_embeddings_table_if_not_exists():
    commands = (
        "CREATE EXTENSION IF NOT EXISTS vector;",
        f"""
        CREATE TABLE IF NOT EXISTS book_embeddings_bert_mpnet (
            embedding_id SERIAL PRIMARY KEY,
            book_isbn13 VARCHAR(13) REFERENCES books(isbn13) ON DELETE CASCADE,
            chunk_sequence INTEGER NOT NULL,
            page_content TEXT NOT NULL,
            embedding VECTOR({EMBEDDING_DIM}) NOT NULL,
            embedding_model_name VARCHAR(255),
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (book_isbn13, chunk_sequence)
        );
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_book_embeddings_bert_mpnet_embedding
        ON book_embeddings_bert_mpnet
        USING hnsw (embedding vector_cosine_ops);
        """
    )
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            for command in commands:
                cur.execute(command)
        conn.commit()
        print("✅ Table 'book_embeddings_bert_mpnet' checked/created successfully for MPNet embeddings.")
    except (Exception, psycopg.DatabaseError) as error:
        print(f"❌ Error creating 'book_embeddings_bert_mpnet' table: {error}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

def fetch_books_for_embedding(conn):
    query = """
        SELECT
            isbn13,
            COALESCE(NULLIF(TRIM(description), ''), NULLIF(TRIM(tagged_description), '')) as text_to_embed
        FROM books
        WHERE COALESCE(NULLIF(TRIM(description), ''), NULLIF(TRIM(tagged_description), '')) IS NOT NULL;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query)
            return [{"isbn13": row[0], "text_to_embed": row[1]} for row in cur.fetchall()]
    except Exception as error:
        print(f"❌ Error fetching books: {error}")
        return []

def insert_book_embedding_to_db(conn, book_isbn13, chunk_sequence, page_content, embedding_vector, model_name):
    sql = """
        INSERT INTO book_embeddings_bert_mpnet (book_isbn13, chunk_sequence, page_content, embedding, embedding_model_name)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING embedding_id;
    """
    print(f"📥 Inserting embedding for ISBN {book_isbn13}, chunk {chunk_sequence}...")
    try:
        with conn.cursor() as cur:
            # Convert numpy array to list if necessary
            if isinstance(embedding_vector, np.ndarray):
                embedding_vector = embedding_vector.tolist()
            elif not isinstance(embedding_vector, list):
                embedding_vector = list(map(float, embedding_vector))
            
            cur.execute(sql, (book_isbn13, chunk_sequence, page_content, embedding_vector, model_name))
            conn.commit()
            return cur.fetchone()[0]
    except Exception as error:
        print(f"❌ Error inserting embedding for ISBN {book_isbn13}, chunk {chunk_sequence}: {error}")
        conn.rollback()
        return None

# --- Main Processing ---
def main():
    print("🚀 Starting script to create book embeddings using MPNet model...")

    # Use CPU for processing
    print("🔧 Using device: cpu")

    create_book_embeddings_table_if_not_exists()

    try:
        print(f"🤖 Loading MPNet model: {BERT_MODEL_NAME}")
        model = SentenceTransformer(BERT_MODEL_NAME)
        print("👍 MPNet model initialized successfully.")
        
        # Get actual embedding dimension from the model
        global EMBEDDING_DIM
        test_embedding = model.encode(["test"], convert_to_tensor=False)
        actual_dim = len(test_embedding[0])
        if actual_dim != EMBEDDING_DIM:
            print(f"⚠️ Updating embedding dimension from {EMBEDDING_DIM} to {actual_dim}")
            EMBEDDING_DIM = actual_dim
            
    except Exception as e:
        print(f"❌ Error initializing MPNet model: {e}")
        return

    text_splitter = CharacterTextSplitter(
        separator="\n",
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
        is_separator_regex=False
    )
    print(f"📜 Text splitter configured with chunk_size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP}.")

    db_conn = None
    try:
        print("🔌 Attempting to connect to database...")
        db_conn = get_db_connection()
        if not db_conn:
            print("❌ Could not connect to database.")
            return
        print("✅ Database connection established successfully.")

        print("📖 Fetching books from database...")
        books = fetch_books_for_embedding(db_conn)
        print(f"📊 Found {len(books)} books with text content.")
        
        if not books:
            print("🤷 No books with valid text found.")
            return
        
        print(f"📚 Processing {len(books)} books.")

        total_inserted = 0
        books_processed = 0

        for i, book in enumerate(books):
            isbn13 = book["isbn13"]
            text_content = book["text_to_embed"]
            if not text_content.strip():
                continue

            temp_doc = Document(page_content=text_content, metadata={"source_isbn": isbn13})
            chunks = text_splitter.split_documents([temp_doc])
            chunk_texts = [c.page_content for c in chunks if c.page_content.strip()]

            if not chunk_texts:
                print(f"⚠️ No valid chunks after splitting ISBN {isbn13}.")
                continue

            book_chunk_count = 0
            
            # Process chunks in batches for efficiency
            for start in range(0, len(chunk_texts), BATCH_SIZE):
                batch = chunk_texts[start:start + BATCH_SIZE]
                if not batch:
                    continue
                    
                try:
                    # Generate embeddings for the batch
                    print(f"🔄 Processing batch of {len(batch)} chunks for ISBN {isbn13}...")
                    embeddings = model.encode(
                        batch,
                        convert_to_tensor=False,
                        show_progress_bar=False,
                        batch_size=BATCH_SIZE
                    )
                    
                    time.sleep(PROCESSING_DELAY)

                    # Insert each embedding
                    for j, embedding_vector in enumerate(embeddings):
                        chunk_idx = start + j
                        chunk_text = batch[j]

                        inserted_id = insert_book_embedding_to_db(
                            db_conn,
                            isbn13,
                            chunk_idx,
                            chunk_text,
                            embedding_vector,
                            BERT_MODEL_NAME
                        )
                        if inserted_id:
                            total_inserted += 1
                            book_chunk_count += 1

                except Exception as e:
                    print(f"❌ Error processing batch for ISBN {isbn13}: {e}")
                    continue

            if book_chunk_count > 0:
                books_processed += 1
                if books_processed % 5 == 0 or i == len(books) - 1:
                    print(f"🔄 Processed {books_processed}/{len(books)} books. ISBN {isbn13} had {book_chunk_count} chunks. Total inserted: {total_inserted}")

        db_conn.commit()
        print("\n✅ Embedding process completed.")
        print(f"Total books processed: {books_processed}")
        print(f"Total embeddings inserted: {total_inserted}")

    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        if db_conn:
            db_conn.rollback()
    finally:
        if db_conn:
            db_conn.close()
            print("🚪 Database connection closed.")

if __name__ == "__main__":
    main()
