import psycopg
import os
from dotenv import load_dotenv
import pandas as pd
import setup_recommendation_system

# Tải biến môi trường
load_dotenv()

# Thông tin kết nối Database
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "MẬT_KHẨU_SUPABASE_CỦA_BẠN")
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
    except psycopg.OperationalError as e:
        print(f"Lỗi kết nối database: {e}")
        raise

def create_books_table_final_schema():
    """Tạo bảng books với schema đầy đủ nhất nếu nó chưa tồn tại."""
    command = """
        CREATE TABLE IF NOT EXISTS books (
            isbn13 VARCHAR(13) PRIMARY KEY,
            isbn10 VARCHAR(10),
            title TEXT,
            title_and_subtitle TEXT,
            authors TEXT,
            categories TEXT,
            simple_categories VARCHAR(255),
            thumbnail TEXT,
            description TEXT,
            tagged_description TEXT,
            published_year INTEGER,
            average_rating REAL,
            num_pages INTEGER,
            ratings_count INTEGER,
            anger REAL,                -- Cột cảm xúc mới
            disgust REAL,              -- Cột cảm xúc mới
            fear REAL,
            joy REAL,
            sadness REAL,
            surprise REAL,
            neutral REAL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
        """
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(command)
        conn.commit()
        print("✅ Bảng 'books' với schema cuối cùng (có anger, disgust) đã được kiểm tra/tạo.")
    except (Exception, psycopg.DatabaseError) as error:
        print(f"Lỗi khi tạo bảng 'books': {error}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

def preprocess_value(value, target_type=str):
    """Chuyển đổi giá trị sang kiểu mong muốn, xử lý NaN, rỗng, và các chuỗi không hợp lệ."""
    if pd.isna(value):
        return None
    
    str_value = str(value).strip().lower()
    if str_value == 'nan' or str_value == '' or str_value == 'none' or str_value == 'null':
        return None
    
    try:
        if target_type == int:
            return int(float(value)) # Chuyển qua float trước để xử lý "123.0"
        if target_type == float:
            return float(value)
        return str(value) # Trả về giá trị gốc dạng chuỗi nếu không phải số
    except ValueError:
        # print(f"Debug: ValueError converting '{value}' to {target_type}. Returning None.")
        return None
    except TypeError: # Xử lý trường hợp value đã là None từ pd.isna
        # print(f"Debug: TypeError for '{value}'. Returning None.")
        return None

def merge_all_csv_data(file_main_emotions_path, file_supplemental_path, file_cleaned_path):
    """Đọc và hợp nhất dữ liệu từ ba file CSV, ưu tiên file_main_emotions_path."""
    try:
        print(f"Đang đọc file chính (có cảm xúc): {file_main_emotions_path}...")
        df_main = pd.read_csv(file_main_emotions_path, dtype={'isbn13': str, 'isbn10': str})
        
        print(f"Đang đọc file bổ sung: {file_supplemental_path}...")
        df_supp = pd.read_csv(file_supplemental_path, dtype={'isbn13': str, 'isbn10': str})
        
        print(f"Đang đọc file đã làm sạch: {file_cleaned_path}...")
        df_cleaned = pd.read_csv(file_cleaned_path, dtype={'isbn13': str, 'isbn10': str})

        # Chuẩn hóa và loại bỏ NaN ở cột isbn13
        for df in [df_main, df_supp, df_cleaned]:
            df.dropna(subset=['isbn13'], inplace=True)
            df['isbn13'] = df['isbn13'].astype(str).str.strip()
            df.set_index('isbn13', inplace=True) # Đặt isbn13 làm index để update/combine dễ hơn

        # Bắt đầu với df_main làm cơ sở
        # Sau đó, cập nhật/thêm từ df_supp, rồi từ df_cleaned
        # df.update(other_df) sẽ cập nhật các giá trị NaN trong df bằng giá trị từ other_df
        # và giữ lại các giá trị không NaN trong df.
        # Để ưu tiên df_main, chúng ta có thể merge và sau đó xử lý NAs.
        # Hoặc, tạo một DataFrame tổng hợp rồi fill.

        # Merge df_main với df_supp, ưu tiên các cột từ df_main nếu có xung đột
        merged_df = df_main.combine_first(df_supp)
        # Tiếp tục merge với df_cleaned, ưu tiên kết quả đã có
        final_df = merged_df.combine_first(df_cleaned)
        
        final_df.reset_index(inplace=True) # Đưa isbn13 trở lại thành cột
        
        print(f"Hợp nhất dữ liệu hoàn tất. Tổng số dòng sau merge: {len(final_df)}")

        processed_data = []
        emotion_columns = ['anger', 'disgust', 'fear', 'joy', 'sadness', 'surprise', 'neutral']

        for index, row in final_df.iterrows():
            # isbn13 là cột quan trọng nhất
            isbn13_val = preprocess_value(row.get('isbn13'))
            if not isbn13_val:
                # print(f"Bỏ qua dòng {index+2} trong file hợp nhất do thiếu isbn13 sau tiền xử lý.")
                continue

            book_data = {'isbn13': isbn13_val}
            
            # Các cột từ file CSV (tên cột trong DataFrame sau khi merge có thể giữ nguyên nếu không có xung đột)
            book_data['isbn10'] = preprocess_value(row.get('isbn10'))
            book_data['title'] = preprocess_value(row.get('title'))
            book_data['title_and_subtitle'] = preprocess_value(row.get('title_and_subtitle'))
            book_data['authors'] = preprocess_value(row.get('authors'))
            book_data['categories'] = preprocess_value(row.get('categories'))
            book_data['simple_categories'] = preprocess_value(row.get('simple_categories'))
            book_data['thumbnail'] = preprocess_value(row.get('thumbnail'))
            book_data['description'] = preprocess_value(row.get('description'))
            book_data['tagged_description'] = preprocess_value(row.get('tagged_description'))
            
            book_data['published_year'] = preprocess_value(row.get('published_year'), target_type=int)
            book_data['average_rating'] = preprocess_value(row.get('average_rating'), target_type=float)
            book_data['num_pages'] = preprocess_value(row.get('num_pages'), target_type=int)
            book_data['ratings_count'] = preprocess_value(row.get('ratings_count'), target_type=int)
            
            for emo_col in emotion_columns:
                book_data[emo_col] = preprocess_value(row.get(emo_col), target_type=float)
            
            processed_data.append(book_data)
        
        print(f"Đã xử lý {len(processed_data)} bản ghi sách hợp lệ.")
        return processed_data

    except FileNotFoundError as e:
        print(f"❌ Lỗi: Không tìm thấy file CSV: {e}")
        return []
    except Exception as e:
        print(f"❌ Lỗi không xác định khi đọc hoặc hợp nhất file CSV: {e}")
        import traceback
        traceback.print_exc()
        return []

def insert_book_to_db(book_data):
    """Thêm dữ liệu sách đầy đủ (bao gồm tất cả cảm xúc) vào bảng books."""
    # Danh sách tất cả các cột trong bảng books (trừ created_at, updated_at là tự động)
    db_columns = [
        "isbn13", "isbn10", "title", "title_and_subtitle", "authors", "categories",
        "simple_categories", "thumbnail", "description", "tagged_description",
        "published_year", "average_rating", "num_pages", "ratings_count",
        "anger", "disgust", "fear", "joy", "sadness", "surprise", "neutral"
    ]
    
    # Xây dựng câu lệnh SQL động dựa trên các cột có trong book_data
    # và đảm bảo chúng khớp với db_columns
    columns_to_insert = [col for col in db_columns if col in book_data and book_data[col] is not None]
    
    if not columns_to_insert or 'isbn13' not in columns_to_insert:
        # print(f"Dữ liệu không đủ để insert cho isbn13 (nếu có): {book_data.get('isbn13')}")
        return None

    cols_str = ", ".join(columns_to_insert)
    placeholders_str = ", ".join([f"%({col})s" for col in columns_to_insert])
    
    update_statements = []
    for col in columns_to_insert:
        if col != 'isbn13': # Không update khóa chính
            update_statements.append(f"{col} = EXCLUDED.{col}")
    update_str = ", ".join(update_statements)

    sql = f"""
        INSERT INTO books ({cols_str})
        VALUES ({placeholders_str})
        ON CONFLICT (isbn13) DO UPDATE SET
            {update_str},
            updated_at = CURRENT_TIMESTAMP
        RETURNING isbn13;
    """
    
    conn = None
    inserted_isbn13 = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Chỉ truyền các key có trong columns_to_insert vào dictionary cho execute
            data_for_execute = {key: book_data[key] for key in columns_to_insert}
            cur.execute(sql, data_for_execute)
            result = cur.fetchone()
            if result:
                inserted_isbn13 = result[0]
        conn.commit()
    except (Exception, psycopg.DatabaseError) as error:
        print(f"Lỗi khi thêm sách {book_data.get('isbn13')}: {error}")
        # print(f"Câu lệnh SQL: {sql}")
        # print(f"Dữ liệu lỗi: {data_for_execute if 'data_for_execute' in locals() else book_data}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()
    return inserted_isbn13

def batch_insert_all_data(all_books_data):
    """Insert hàng loạt dữ liệu sách đầy đủ đã hợp nhất."""
    if not all_books_data:
        print("Không có dữ liệu sách nào để insert.")
        return

    print(f"🚀 Bắt đầu insert {len(all_books_data)} bản ghi sách (đầy đủ) vào database...")
    inserted_count = 0
    failed_count = 0

    for i, book_data in enumerate(all_books_data):
        if not book_data.get('isbn13'):
            # print(f"⚠️ Bỏ qua bản ghi thứ {i+1} do thiếu isbn13.")
            failed_count += 1
            continue
        
        result_isbn = insert_book_to_db(book_data)
        if result_isbn:
            inserted_count += 1
            if inserted_count % 100 == 0:
                print(f"Đã insert {inserted_count} sách...")
        else:
            failed_count += 1
            # print(f"Không thể insert sách với dữ liệu: {book_data}")
    
    print(f"\n✅ Hoàn tất insert dữ liệu hợp nhất (đầy đủ).")
    print(f"📚 Số sách được thêm/cập nhật thành công: {inserted_count}")
    if failed_count > 0:
        print(f"❌ Số sách không thể insert (do thiếu isbn13 hoặc lỗi khác): {failed_count}")


if __name__ == "__main__":
    # Đảm bảo bảng 'books' tồn tại với schema cập nhật
    create_books_table_final_schema()
    print("-" * 30)

    # Đường dẫn đến các file CSV
    file_main_emotions = "books_with_emotions.csv" # File này giả định chứa các cột cảm xúc
    file_supplemental = "books_with_categories.csv"  
    file_cleaned = "books_cleaned.csv"

    # Hợp nhất dữ liệu từ các file CSV
    merged_book_list = merge_all_csv_data(file_main_emotions, file_supplemental, file_cleaned)

    # Insert dữ liệu đã hợp nhất vào database
    if merged_book_list:
        batch_insert_all_data(merged_book_list)
    else:
        print("Không có dữ liệu để insert sau khi hợp nhất.")
        
    # Setup recommendation system tables (optional)
    try:
        print("\nSetting up recommendation system tables...")
        setup_recommendation_system.setup_recommendation_tables()
    except ImportError:
        print("\nSkipping recommendation system setup. Run setup_recommendation_system.py separately.")
    except Exception as e:
        print(f"\nError setting up recommendation system: {e}")
        print("Run setup_recommendation_system.py separately to complete setup.")