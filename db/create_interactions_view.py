#!/usr/bin/env python3
import os
import psycopg
from dotenv import load_dotenv

# Tải biến môi trường
load_dotenv()

# Thông tin kết nối Database
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "")
DB_PORT = os.getenv("DB_PORT", "5432")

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
    except Exception as e:
        print(f"❌ Error connecting to DB: {e}")
        return None

def create_user_item_interactions_view():
    """Tạo view để tổng hợp tương tác người dùng với sách."""
    conn = get_db_connection()
    if not conn:
        print("❌ Failed to connect to database")
        return
    
    try:
        with conn.cursor() as cur:
            # Kiểm tra cấu trúc bảng bookshelf để xác định các cột có sẵn
            cur.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'bookshelf'
            """)
            bookshelf_columns = [row[0] for row in cur.fetchall()]
            print(f"ℹ️ Bookshelf columns: {bookshelf_columns}")
            
            # Xác định các cột thời gian dựa trên cấu trúc bảng
            has_created_at = 'created_at' in bookshelf_columns
            has_updated_at = 'updated_at' in bookshelf_columns
            
            if not has_created_at or not has_updated_at:
                print("⚠️ Missing timestamp columns in bookshelf table, using NOW() instead")
            
            # Xây dựng phần interaction_date và last_interaction
            interaction_date = "b.created_at" if has_created_at else "NOW()"
            last_interaction = "b.updated_at" if has_updated_at else "NOW()"
            days_since = f"EXTRACT(EPOCH FROM (NOW() - {last_interaction}))/86400" 
            
            # Kiểm tra xem view đã tồn tại chưa
            cur.execute("SELECT to_regclass('public.user_item_interactions')")
            view_exists = cur.fetchone()[0]
            
            if view_exists:
                print("ℹ️ Dropping existing view")
                cur.execute("DROP VIEW user_item_interactions")
            
            # Xây dựng và thực thi truy vấn SQL
            query = f"""
                CREATE VIEW user_item_interactions AS
                SELECT 
                    b.user_id, 
                    b.isbn13, 
                    b.personal_rating as explicit_rating,
                    CASE
                        WHEN b.status = 'read' THEN 4.0
                        WHEN b.status = 'currently_reading' THEN 3.0
                        WHEN b.status = 'want_to_read' THEN 1.0
                        ELSE 0.0
                    END as implicit_rating => personal_rating, 
                    b.date_finished,
                    b.date_started,
                    b.status,
                    'bookshelf' as source,
                    {interaction_date} as interaction_date,
                    {last_interaction} as last_interaction,
                    {days_since} as days_since_interaction
                FROM bookshelf b
                
                UNION ALL
                
                SELECT 
                    f.user_id,
                    f.isbn13,
                    5.0 as explicit_rating,
                    5.0 as implicit_rating,
                    f.created_at as date_finished,
                    f.created_at as date_started,
                    'favorite' as status,
                    'favorites' as source,
                    f.created_at as interaction_date,
                    f.updated_at as last_interaction,
                    EXTRACT(EPOCH FROM (NOW() - f.updated_at))/86400 as days_since_interaction
                FROM favorites f;
            """
            
            print(f"Executing view creation query...")
            cur.execute(query)
            
            conn.commit()
            print("✅ User-Item Interactions view created successfully")
    except Exception as e:
        print(f"❌ Error creating view: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    create_user_item_interactions_view()
    print("Done!")