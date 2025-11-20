import os
import sys
import psycopg
import random
from dotenv import load_dotenv
from datetime import datetime, timedelta

# Load environment variables
load_dotenv()

# Database configuration
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT", "5432")

def get_db_connection():
    """Create and return a database connection."""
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
        print(f"❌ Error connecting to database: {e}")
        return None

def clear_fake_data():
    """
    Xóa tất cả dữ liệu giả từ bảng bookshelf và favorites
    """
    conn = get_db_connection()
    if not conn:
        print("❌ Failed to connect to database")
        return False
    
    try:
        with conn.cursor() as cur:
            # Đếm số lượng record trước khi xóa
            cur.execute("SELECT COUNT(*) FROM bookshelf")
            bookshelf_count = cur.fetchone()[0]
            
            cur.execute("SELECT COUNT(*) FROM favorites")
            favorites_count = cur.fetchone()[0]
            
            print(f"📊 Trước khi xóa: {bookshelf_count} bookshelf entries, {favorites_count} favorites entries")
            
            # Xóa tất cả dữ liệu từ bookshelf
            print("🗑️ Xóa dữ liệu từ bảng bookshelf...")
            cur.execute("DELETE FROM bookshelf")
            bookshelf_deleted = cur.rowcount
            
            # Xóa tất cả dữ liệu từ favorites
            print("🗑️ Xóa dữ liệu từ bảng favorites...")
            cur.execute("DELETE FROM favorites")
            favorites_deleted = cur.rowcount
            
            conn.commit()
            print(f"✅ Đã xóa {bookshelf_deleted} bookshelf entries và {favorites_deleted} favorites entries")
            
            return True
            
    except Exception as e:
        print(f"❌ Lỗi khi xóa dữ liệu giả: {e}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def generate_fake_bookshelf_entries(num_users=30, books_per_user=10):
    """
    Tạo dữ liệu giả cho bảng bookshelf
    
    Args:
        num_users: Số người dùng giả cần tạo
        books_per_user: Số lượng sách trung bình mỗi người dùng
    """
    conn = get_db_connection()
    if not conn:
        print("❌ Failed to connect to database")
        return False
    
    try:
        with conn.cursor() as cur:
            # Lấy danh sách tất cả người dùng
            cur.execute("SELECT user_id FROM users")
            existing_users = [row[0] for row in cur.fetchall()]
            
            # Nếu không có đủ người dùng, sử dụng những người dùng hiện có
            if len(existing_users) < num_users:
                print(f"⚠️ Chỉ tìm thấy {len(existing_users)} người dùng trong hệ thống, sẽ sử dụng tất cả")
                user_ids = existing_users
            else:
                print(f"✅ Tìm thấy {len(existing_users)} người dùng, sẽ chọn ngẫu nhiên {num_users}")
                user_ids = random.sample(existing_users, num_users)
            
            # Lấy danh sách tất cả sách
            cur.execute("SELECT isbn13 FROM books")
            all_books = [row[0] for row in cur.fetchall()]
            
            if not all_books:
                print("❌ Không tìm thấy sách nào trong hệ thống")
                return False
            
            print(f"✅ Tìm thấy {len(all_books)} sách")
            
            # Tạo bookshelf entries giả
            bookshelf_data = []
            total_entries = 0
            
            for user_id in user_ids:
                # Số lượng sách mà người dùng này sẽ có trong bookshelf (ngẫu nhiên ±30%)
                num_books = int(books_per_user * random.uniform(0.7, 1.3))
                # Chọn sách ngẫu nhiên cho người dùng này
                user_books = random.sample(all_books, min(num_books, len(all_books)))
                
                for isbn13 in user_books:
                    # Status ngẫu nhiên
                    status = random.choices(
                        ['read', 'currently_reading', 'want_to_read'],
                        weights=[0.6, 0.2, 0.2]
                    )[0]
                    
                    # Thời gian đọc
                    days_ago = random.randint(1, 365)
                    added_at = datetime.now() - timedelta(days=days_ago)
                    updated_at = added_at
                    
                    date_started = None
                    date_finished = None
                    
                    if status == 'read':
                        date_started = added_at - timedelta(days=random.randint(5, 30))
                        date_finished = added_at
                    elif status == 'currently_reading':
                        date_started = added_at
                        date_finished = None
                    
                    bookshelf_data.append((
                        user_id,
                        isbn13,
                        status,
                        date_started,
                        date_finished,
                        added_at,
                        updated_at
                    ))
                    total_entries += 1
            
            print(f"✅ Đã tạo {total_entries} bookshelf entries giả")
            
            # Insert vào database theo batch
            batch_size = 500
            for i in range(0, len(bookshelf_data), batch_size):
                batch = bookshelf_data[i:i+batch_size]
                
                # Chuẩn bị các tham số cho batch insert
                values_list = []
                params = []
                
                for data in batch:
                    values_list.append("(DEFAULT, %s, %s, %s, %s, %s, %s, %s)")
                    params.extend(data)
                
                values_clause = ", ".join(values_list)
                
                try:
                    query = f"""
                        INSERT INTO bookshelf (id, user_id, isbn13, status, date_started, date_finished, added_at, updated_at)
                        VALUES {values_clause}
                        ON CONFLICT (user_id, isbn13) 
                        DO UPDATE SET 
                            status = EXCLUDED.status,
                            date_started = EXCLUDED.date_started,
                            date_finished = EXCLUDED.date_finished,
                            updated_at = EXCLUDED.updated_at
                    """
                    
                    cur.execute(query, params)
                    conn.commit()
                    print(f"✅ Đã insert batch {i//batch_size + 1}/{(len(bookshelf_data) + batch_size - 1)//batch_size}")
                except Exception as e:
                    print(f"❌ Lỗi khi insert batch: {e}")
                    conn.rollback()
            
            print(f"✅ Hoàn thành việc tạo {total_entries} bookshelf entries giả")
            return True
            
    except Exception as e:
        print(f"❌ Lỗi khi tạo bookshelf entries giả: {e}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def generate_fake_favorites(num_users=20, fav_per_user=5):
    """
    Tạo dữ liệu giả cho bảng favorites
    
    Args:
        num_users: Số người dùng giả cần tạo favorites
        fav_per_user: Số lượng sách yêu thích trung bình mỗi người dùng
    """
    conn = get_db_connection()
    if not conn:
        print("❌ Failed to connect to database")
        return False
    
    try:
        with conn.cursor() as cur:
            # Lấy danh sách tất cả người dùng
            cur.execute("SELECT user_id FROM users")
            existing_users = [row[0] for row in cur.fetchall()]
            
            # Nếu không có đủ người dùng, sử dụng những người dùng hiện có
            if len(existing_users) < num_users:
                print(f"⚠️ Chỉ tìm thấy {len(existing_users)} người dùng trong hệ thống, sẽ sử dụng tất cả")
                user_ids = existing_users
            else:
                print(f"✅ Tìm thấy {len(existing_users)} người dùng, sẽ chọn ngẫu nhiên {num_users}")
                user_ids = random.sample(existing_users, num_users)
            
            # Lấy danh sách tất cả sách
            cur.execute("SELECT isbn13 FROM books")
            all_books = [row[0] for row in cur.fetchall()]
            
            if not all_books:
                print("❌ Không tìm thấy sách nào trong hệ thống")
                return False
            
            print(f"✅ Tìm thấy {len(all_books)} sách")
            
            # Tạo favorites entries giả
            favorites_data = []
            total_entries = 0
            
            for user_id in user_ids:
                # Số lượng sách yêu thích mà người dùng này sẽ có (ngẫu nhiên ±30%)
                num_favs = int(fav_per_user * random.uniform(0.7, 1.3))
                # Chọn sách ngẫu nhiên cho người dùng này
                user_books = random.sample(all_books, min(num_favs, len(all_books)))
                
                for isbn13 in user_books:
                    # Thời gian thêm vào favorites
                    days_ago = random.randint(1, 365)
                    created_at = datetime.now() - timedelta(days=days_ago)
                    updated_at = created_at
                    
                    favorites_data.append((
                        user_id,
                        isbn13,
                        created_at,
                        updated_at
                    ))
                    total_entries += 1
            
            print(f"✅ Đã tạo {total_entries} favorites entries giả")
            
            # Insert vào database theo batch
            batch_size = 500
            for i in range(0, len(favorites_data), batch_size):
                batch = favorites_data[i:i+batch_size]
                
                # Chuẩn bị các tham số cho batch insert
                values_list = []
                params = []
                
                for data in batch:
                    values_list.append("(DEFAULT, %s, %s, %s, %s)")
                    params.extend(data)
                
                values_clause = ", ".join(values_list)
                
                try:
                    query = f"""
                        INSERT INTO favorites (id, user_id, isbn13, created_at, updated_at)
                        VALUES {values_clause}
                        ON CONFLICT (user_id, isbn13) 
                        DO UPDATE SET 
                            updated_at = EXCLUDED.updated_at
                    """
                    
                    cur.execute(query, params)
                    conn.commit()
                    print(f"✅ Đã insert batch {i//batch_size + 1}/{(len(favorites_data) + batch_size - 1)//batch_size}")
                except Exception as e:
                    print(f"❌ Lỗi khi insert batch: {e}")
                    conn.rollback()
            
            print(f"✅ Hoàn thành việc tạo {total_entries} favorites entries giả")
            return True
            
    except Exception as e:
        print(f"❌ Lỗi khi tạo favorites entries giả: {e}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def recreate_interactions_view():
    """
    Tạo lại view user_item_interactions sau khi đã có dữ liệu
    """
    conn = get_db_connection()
    if not conn:
        print("❌ Failed to connect to database")
        return False
    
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
            has_added_at = 'added_at' in bookshelf_columns
            has_updated_at = 'updated_at' in bookshelf_columns
            
            if not has_added_at or not has_updated_at:
                print("⚠️ Missing timestamp columns in bookshelf table, using NOW() instead")
            
            # Xây dựng phần interaction_date và last_interaction
            interaction_date = "b.added_at" if has_added_at else "NOW()"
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
                    NULL as explicit_rating,
                    CASE
                        WHEN b.status = 'read' THEN 4.0
                        WHEN b.status = 'currently_reading' THEN 3.0
                        WHEN b.status = 'want_to_read' THEN 1.0
                        ELSE 0.0
                    END as implicit_rating,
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
            return True
    except Exception as e:
        print(f"❌ Error creating view: {e}")
        return False
    finally:
        conn.close()

if __name__ == "__main__":
    print("🚀 Bắt đầu tạo dữ liệu giả cho interactions view...")
    
    # Xóa dữ liệu cũ trước
    print("\n=== Xóa dữ liệu cũ ===")
    clear_success = clear_fake_data()
    
    if not clear_success:
        print("❌ Không thể xóa dữ liệu cũ, dừng script")
        sys.exit(1)
    
    # Tạo bookshelf entries
    print("\n=== Tạo dữ liệu bookshelf ===")
    bookshelf_success = generate_fake_bookshelf_entries(30, 15)
    
    # Tạo favorites entries
    print("\n=== Tạo dữ liệu favorites ===")
    favorites_success = generate_fake_favorites(20, 5)
    
    # Tạo lại view
    print("\n=== Tạo lại user_item_interactions view ===")
    view_success = recreate_interactions_view()
    
    if bookshelf_success and favorites_success and view_success:
        print("\n✅ Hoàn thành tạo dữ liệu giả cho interactions view!")
        print("\n💡 Tiếp theo, thử chạy API endpoint để xem kết quả!")
    else:
        print("\n❌ Có lỗi xảy ra trong quá trình tạo dữ liệu")