import os
from dotenv import load_dotenv
import psycopg
import litellm
from mistralai import Mistral

# Load environment variables
load_dotenv()

# DB config
DB_HOST = os.getenv("DB_HOST")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT", "5432")

# Mistral API config
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")
MISTRAL_EMBED_MODEL = "mistral-embed"
EMBEDDING_DIM = 1024

# LLM model for generation (LiteLLM supports multiple providers)
litellm.api_key = os.getenv("LITELLM_API_KEY")  # e.g., OpenAI key
GENERATION_MODEL = "ollama/phi"  # or mistral-7b-instruct, etc.

# Connect to PostgreSQL
def get_db_conn():
    return psycopg.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        port=DB_PORT
    )

# Generate embedding for user input
def get_embedding(text: str):
    client = Mistral(api_key=MISTRAL_API_KEY)
    response = client.embeddings.create(
        model=MISTRAL_EMBED_MODEL,
        inputs=[text]
    )
    return response.data[0].embedding

# Search for similar books in DB
def semantic_search(user_embedding, top_k=3):
    sql = f"""
    SELECT 
        b.title, 
        b.authors, 
        be.page_content,
       1 - (be.embedding <=> %(embedding)s::vector) AS similarity
    FROM book_embeddings be
    JOIN books b ON b.isbn13 = be.book_isbn13
     ORDER BY be.embedding <=> %(embedding)s::vector
    LIMIT {top_k};
    """
    conn = get_db_conn()
    try:
        vector_str ="[" + ",".join(f"{x:.8f}" for x in user_embedding) + "]"
        with conn.cursor() as cur:
            cur.execute(sql, {"embedding": vector_str})
            return cur.fetchall()
    finally:
        conn.close()

# Generate natural language output using LLM
def generate_response(user_query, matching_chunks):
    context = "\n\n".join([f"Title: {row[0]}\nAuthor(s): {row[1]}\nExcerpt: {row[2]}" for row in matching_chunks])
    prompt = f"""You are a helpful assistant. The user searched: "{user_query}"

Based on the following book excerpts, summarize or suggest relevant books or insights:

{context}

Respond in natural language:
"""
    response = litellm.completion(
        model=GENERATION_MODEL,
        messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message["content"]
def parse_user_input(user_input: str):
    prompt = f"""
You are a smart NLP assistant that extracts structured information from user input.

Your task is to analyze the user's query about book search and extract the following:

- `keyword`: A list of 3 to 5 relevant semantic keywords that best represent the user's intent or the kind of books they are looking for. If the user gives a book title or example, extract thematic keywords (e.g., "Naruto" → ["ninja", "battle", "fantasy", "friendship"]).
- `numberOfBooks`: An integer value representing how many books the user wants to see. If not mentioned, default to 3.

### Input: 
"{user_input}"

### Output format (in JSON):
{{
  "keyword": [ "..." ],
  "numberOfBooks": ...
}}

Only return valid JSON. Don't include explanations or anything outside the JSON block.
"""

    response = litellm.completion(
        model="ollama/phi",  # or any other LLM model you prefer
        messages=[{"role": "user", "content": prompt}],
        stream=False  # Set to True if you want streaming responses
    )
    print(response)
    import json
    try:
        parsed_json = json.loads(response.choices[0].message["content"].replace("```json", "").replace("```", "").strip())      
        print("✅ Parsed user input:", parsed_json)
        return parsed_json
    except Exception as e:
        print("❌ Error parsing response:", e)
        print("Raw response:", response.choices[0].message["content"])
        return {"keyword": [], "numberOfBooks": 3}
# Main app logic
def main():
    print("📚 Welcome to Semantic Book Finder!")
    query = input("What are you looking for? ")
    parsed_input = parse_user_input(query)

    embedding = get_embedding(" ".join(parsed_input["keyword"]))
    print("🔎 Searching for semantically similar books...")
    print(f"Number of books to find: {parsed_input['numberOfBooks']}")
    matches = semantic_search(embedding, top_k=parsed_input["numberOfBooks"])
    print(f"Found {len(matches)} similar books with titles: {[row[0] for row in matches]}")
    if not matches:
        print("❌ No similar books found.")
        return

    print("💬 Generating answer using LLM...")
    answer = generate_response(query, matches)
    print("\n🧠 AI Response:\n")
    print(answer)

if __name__ == "__main__":
    main()
