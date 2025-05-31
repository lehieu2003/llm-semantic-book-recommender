import psycopg
import os
from dotenv import load_dotenv

# Tải biến môi trường (ví dụ: từ file .env)
load_dotenv()
# postgresql://postgres:[YOUR-PASSWORD]@:5432/postgres
# Thông tin kết nối Database - Thay đổi cho phù hợp
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "book_recommendation_db")
DB_USER = os.getenv("DB_USER", "your_user") # Thay user của bạn
DB_PASS = os.getenv("DB_PASS", "your_password") # Thay password của bạn
DB_PORT = os.getenv("DB_PORT", "5432")

# Kích thước của vector embedding (ví dụ: all-mpnet-base-v2 là 768)
EMBEDDING_DIM = 768

def get_db_connection():
    """Tạo và trả về một kết nối đến database."""
    try:
        conn = psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT
        )
        return conn
    except psycopg.OperationalError as e:
        print(f"Lỗi kết nối database: {e}")
        raise

def create_tables():
    """Tạo các bảng books và book_embeddings nếu chúng chưa tồn tại."""
    commands = (
        """
        CREATE EXTENSION IF NOT EXISTS vector;
        """,
        """
        CREATE TABLE IF NOT EXISTS books (
            isbn13 VARCHAR(13) PRIMARY KEY,
            title TEXT NOT NULL,
            authors TEXT,
            description TEXT,
            simple_categories VARCHAR(255),
            large_thumbnail_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS book_embeddings (
            embedding_id SERIAL PRIMARY KEY,
            book_isbn13 VARCHAR(13) REFERENCES books(isbn13) ON DELETE CASCADE,
            chunk_sequence INTEGER NOT NULL,
            page_content TEXT NOT NULL,
            embedding VECTOR(%(embedding_dim)s) NOT NULL,
            embedding_model_name VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (book_isbn13, chunk_sequence)
        );
        """ % {'embedding_dim': EMBEDDING_DIM}, # Định dạng kích thước vector vào câu lệnh SQL
        """
        CREATE INDEX IF NOT EXISTS idx_book_embeddings_on_embedding
        ON book_embeddings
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
        print("✨ Các bảng đã được tạo hoặc đã tồn tại.")
    except (Exception, psycopg.DatabaseError) as error:
        print(f"Lỗi khi tạo bảng: {error}")
    finally:
        if conn:
            conn.close()

def insert_book(isbn13, title, authors=None, description=None, simple_categories=None, large_thumbnail_url=None):
    """Thêm một sách mới vào bảng books."""
    sql = """
        INSERT INTO books (isbn13, title, authors, description, simple_categories, large_thumbnail_url)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (isbn13) DO UPDATE SET
            title = EXCLUDED.title,
            authors = EXCLUDED.authors,
            description = EXCLUDED.description,
            simple_categories = EXCLUDED.simple_categories,
            large_thumbnail_url = EXCLUDED.large_thumbnail_url,
            updated_at = CURRENT_TIMESTAMP
        RETURNING isbn13;
    """
    conn = None
    inserted_isbn13 = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(sql, (isbn13, title, authors, description, simple_categories, large_thumbnail_url))
            inserted_isbn13 = cur.fetchone()[0]
        conn.commit()
        # print(f"📚 Sách với ISBN {inserted_isbn13} đã được thêm/cập nhật.")
    except (Exception, psycopg.DatabaseError) as error:
        print(f"Lỗi khi thêm sách {isbn13}: {error}")
        if conn:
            conn.rollback() # Rollback nếu có lỗi
    finally:
        if conn:
            conn.close()
    return inserted_isbn13

def insert_book_embedding(book_isbn13, chunk_sequence, page_content, embedding_vector, embedding_model_name="all-mpnet-base-v2"):
    """Thêm một embedding của sách vào bảng book_embeddings."""
    # pgvector cần vector dưới dạng chuỗi '[f1,f2,...]' hoặc list/numpy array
    # Psycopg 3 xử lý list/numpy array tự động cho kiểu vector.
    sql = """
        INSERT INTO book_embeddings (book_isbn13, chunk_sequence, page_content, embedding, embedding_model_name)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (book_isbn13, chunk_sequence) DO UPDATE SET
            page_content = EXCLUDED.page_content,
            embedding = EXCLUDED.embedding,
            embedding_model_name = EXCLUDED.embedding_model_name
        RETURNING embedding_id;
    """
    conn = None
    embedding_id = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(sql, (book_isbn13, chunk_sequence, page_content, embedding_vector, embedding_model_name))
            embedding_id = cur.fetchone()[0]
        conn.commit()
        # print(f"🧬 Embedding ID {embedding_id} cho sách {book_isbn13}, chunk {chunk_sequence} đã được thêm/cập nhật.")
    except (Exception, psycopg.DatabaseError) as error:
        print(f"Lỗi khi thêm embedding cho sách {book_isbn13}, chunk {chunk_sequence}: {error}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()
    return embedding_id

# === Ví dụ sử dụng ===
if __name__ == "__main__":
    print("🚀 Bắt đầu quá trình thiết lập database và thêm dữ liệu mẫu...")

    # 1. Tạo bảng (chạy một lần hoặc khi cần)
    create_tables()
    print("-" * 30)
