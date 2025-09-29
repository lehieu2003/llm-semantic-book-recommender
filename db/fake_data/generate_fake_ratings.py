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

def generate_fake_ratings(num_users=50, ratings_per_user=20):
    """
    Tạo dữ liệu ratings giả cho hệ thống đề xuất.
    
    Args:
        num_users: Số người dùng giả cần tạo
        ratings_per_user: Số lượng đánh giá trung bình mỗi người dùng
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
            
            # Tạo ratings giả
            ratings_data = []
            total_ratings = 0
            
            for user_id in user_ids:
                # Số lượng sách mà người dùng này sẽ đánh giá (ngẫu nhiên ±30%)
                num_ratings = int(ratings_per_user * random.uniform(0.7, 1.3))
                # Chọn sách ngẫu nhiên cho người dùng này
                user_books = random.sample(all_books, min(num_ratings, len(all_books)))
                
                for isbn13 in user_books:
                    # Tạo rating ngẫu nhiên từ 1-5 (có thể là số thập phân)
                    rating = round(random.uniform(1, 5), 1)
                    # Phần lớn đánh giá sẽ là tích cực (>3) để tạo dữ liệu tốt hơn
                    if random.random() < 0.7:
                        rating = round(random.uniform(3, 5), 1)
                    
                    # Trọng số rating (hầu hết là 1.0)
                    weight = 1.0
                    
                    # Thời gian tạo trong khoảng 1 năm trở lại
                    days_ago = random.randint(1, 365)
                    created_at = datetime.now() - timedelta(days=days_ago)
                    updated_at = created_at
                    
                    # Loại rating (chủ yếu là explicit)
                    rating_source = random.choices(
                        ['explicit', 'implicit_bookshelf', 'implicit_favorite'], 
                        weights=[0.7, 0.2, 0.1]
                    )[0]
                    
                    ratings_data.append((
                        user_id, 
                        isbn13, 
                        rating, 
                        rating_source, 
                        weight, 
                        created_at, 
                        updated_at
                    ))
                    total_ratings += 1
            
            print(f"✅ Đã tạo {total_ratings} ratings giả")
            
            # Insert vào database theo batch
            batch_size = 500
            for i in range(0, len(ratings_data), batch_size):
                batch = ratings_data[i:i+batch_size]
                
                # Chuẩn bị các tham số cho batch insert
                values_list = []
                params = []
                
                for data in batch:
                    values_list.append("(DEFAULT, %s, %s, %s, %s, %s, %s, %s)")
                    params.extend(data)
                
                values_clause = ", ".join(values_list)
                
                try:
                    query = f"""
                        INSERT INTO ratings (id, user_id, isbn13, rating, rating_source, weight, created_at, updated_at)
                        VALUES {values_clause}
                        ON CONFLICT (user_id, isbn13, rating_source) 
                        DO UPDATE SET 
                            rating = EXCLUDED.rating,
                            weight = EXCLUDED.weight,
                            updated_at = EXCLUDED.updated_at
                    """
                    
                    cur.execute(query, params)
                    conn.commit()
                    print(f"✅ Đã insert batch {i//batch_size + 1}/{(len(ratings_data) + batch_size - 1)//batch_size}")
                except Exception as e:
                    print(f"❌ Lỗi khi insert batch: {e}")
                    conn.rollback()
            
            print(f"✅ Hoàn thành việc tạo {total_ratings} ratings giả")
            return True
            
    except Exception as e:
        print(f"❌ Lỗi khi tạo ratings giả: {e}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    print("🚀 Bắt đầu tạo dữ liệu ratings giả...")
    try:
        num_users = int(input("Nhập số lượng người dùng (mặc định: 50): ") or "50")
        ratings_per_user = int(input("Nhập số ratings trung bình mỗi người dùng (mặc định: 20): ") or "20")
    except ValueError:
        print("⚠️ Giá trị không hợp lệ, sử dụng giá trị mặc định")
        num_users = 50
        ratings_per_user = 20
    
    success = generate_fake_ratings(num_users, ratings_per_user)
    
    if success:
        print("\n💡 Tiếp theo, hãy chạy lại script tính toán ma trận tương đồng:")
        print("python db/create_similarity_matrices.py")