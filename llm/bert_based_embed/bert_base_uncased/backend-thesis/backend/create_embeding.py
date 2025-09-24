# !pip install psycopg2-binary sentence-transformers

import psycopg2
from psycopg2.extras import execute_values
from sentence_transformers import SentenceTransformer
import torch

print("GPU available:", torch.cuda.is_available())  # True nếu GPU bật

# Load model
model = SentenceTransformer("intfloat/multilingual-e5-large", device="cuda")

# DB config
DB_HOST = "aws-0-ap-southeast-1.pooler.supabase.com"
DB_NAME = "postgres"
DB_USER = "postgres.gprayrwxepherjifncqm"
DB_PASS = "Lehieu2003"
DB_PORT = "5432"

conn = psycopg2.connect(
    host=DB_HOST,
    dbname=DB_NAME,
    user=DB_USER,
    password=DB_PASS,
    port=DB_PORT
)
cur = conn.cursor()

# Query all rows
cur.execute("SELECT * FROM public.books;")
rows = cur.fetchall()
print(f"📚 Tổng số sách: {len(rows)}")

texts = []
isbns = []

for row in rows:
    isbn13 = row[0] or ""
    title = row[2] or ""
    title_and_subtitle = row[3] or ""
    authors = row[4] or ""
    categories = row[5] or ""
    simple_categories = row[6] or ""
    description = row[8] or ""

    content = (
        f"Title: {title}. "
        f"Subtitle: {title_and_subtitle}. "
        f"Author(s): {authors}. "
        f"Categories: {categories} ({simple_categories}). "
        f"Description: {description}"
    ).strip()

    if len(content) > 2000:
        content = content[:2000]

    texts.append(content)
    isbns.append(isbn13)

# Encode theo batch
print("🚀 Đang encode embeddings...")
embeddings = model.encode(
    texts,
    batch_size=64,          # có thể chỉnh 32–128 tùy VRAM
    show_progress_bar=True,
    convert_to_numpy=True
).tolist()

# Gom thành data để insert
data = list(zip(isbns, embeddings))

# Insert batch vào DB
print("💾 Đang insert vào DB...")
execute_values(
    cur,
    """
    INSERT INTO public.book_embeddings_v2 (isbn13, embedding)
    VALUES %s
    ON CONFLICT (isbn13) DO UPDATE SET embedding = EXCLUDED.embedding;
    """,
    data,
    page_size=500   # mỗi lần insert 500 rows
)
conn.commit()

cur.close()
conn.close()

print(f"🎉 Hoàn tất! Tổng số sách đã xử lý: {len(rows)}")
