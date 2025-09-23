import os
from dotenv import load_dotenv
import psycopg
import litellm
from sentence_transformers import SentenceTransformer
import json
import re
import time
import random

# Load environment variables
load_dotenv()

# DB config
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT", "5432")

# BERT model configuration
BERT_MODEL_NAME = "bert-base-uncased"

# LLM model for generation
litellm.api_key = os.getenv("LITELLM_API_KEY")
GENERATION_MODEL = "gemini/gemini-2.0-flash"

# Retry configuration
MAX_RETRIES = 3
BASE_DELAY = 1  # seconds
MAX_DELAY = 10  # seconds

# Initialize BERT model globally
print(f"🤖 Loading BERT model: {BERT_MODEL_NAME}")
bert_model = SentenceTransformer(BERT_MODEL_NAME)
print("✅ BERT model loaded successfully")

# Connect to PostgreSQL
def get_db_conn():
    try:
        return psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT
        )
    except Exception as e:
        print(f"❌ Error connecting to DB: {e}")
        return None

# Generate embedding for user input using BERT
def get_embedding(text: str):
    try:
        embedding = bert_model.encode([text], convert_to_tensor=False, show_progress_bar=False)
        return embedding[0].tolist()
    except Exception as e:
        print(f"❌ Error generating embedding: {e}")
        return None

# Exact book search using BERT embeddings
def exact_book_search(keyword: str, top_k=3):
    embedding = get_embedding(keyword)
    if not embedding:
        return []
    
    query = """
    SELECT 
        b.isbn13,
        b.title,
        b.authors,
        be.page_content,
        1 - (be.embedding <=> %(embedding)s::vector) AS similarity
    FROM book_embeddings_bert_base be
    JOIN books b ON b.isbn13 = be.book_isbn13
    ORDER BY be.embedding <=> %(embedding)s::vector
    LIMIT %(top_k)s;
    """
    
    conn = get_db_conn()
    if not conn:
        return []
    
    try:
        vector_str = "[" + ",".join(f"{x:.8f}" for x in embedding) + "]"
        with conn.cursor() as cur:
            cur.execute(query, {"embedding": vector_str, "top_k": top_k})
            return cur.fetchall()
    except Exception as e:
        print(f"❌ Error in exact search: {e}")
        return []
    finally:
        conn.close()

# Thematic search using BERT embeddings
def thematic_search(keywords: list, top_k=3):
    combined_text = " ".join(keywords)
    embedding = get_embedding(combined_text)
    if not embedding:
        return []
    
    query = """
    SELECT 
        b.title, 
        b.authors, 
        be.page_content,
        1 - (be.embedding <=> %(embedding)s::vector) AS similarity
    FROM book_embeddings_bert_base be
    JOIN books b ON b.isbn13 = be.book_isbn13
    ORDER BY be.embedding <=> %(embedding)s::vector
    LIMIT %(top_k)s;
    """
    
    conn = get_db_conn()
    if not conn:
        return []
    
    try:
        vector_str = "[" + ",".join(f"{x:.8f}" for x in embedding) + "]"
        with conn.cursor() as cur:
            cur.execute(query, {"embedding": vector_str, "top_k": top_k})
            return cur.fetchall()
    except Exception as e:
        print(f"❌ Error in thematic search: {e}")
        return []
    finally:
        conn.close()

# Helper function for API calls with retry logic
def call_llm_with_retry(prompt, max_retries=MAX_RETRIES):
    """Call LiteLLM API with exponential backoff retry logic"""
    for attempt in range(max_retries):
        try:
            response = litellm.completion(
                model=GENERATION_MODEL,
                messages=[{"role": "user", "content": prompt}],
                timeout=30  # 30 second timeout
            )
            return response.choices[0].message["content"]
        except Exception as e:
            error_str = str(e).lower()
            
            # Check if it's a retryable error
            if any(keyword in error_str for keyword in ["overloaded", "unavailable", "503", "timeout", "rate limit"]):
                if attempt < max_retries - 1:
                    # Calculate delay with exponential backoff and jitter
                    delay = min(BASE_DELAY * (2 ** attempt) + random.uniform(0, 1), MAX_DELAY)
                    print(f"⏳ API temporarily unavailable (attempt {attempt + 1}/{max_retries}). Retrying in {delay:.1f}s...")
                    time.sleep(delay)
                    continue
                else:
                    print(f"❌ API service unavailable after {max_retries} attempts: {e}")
                    return None
            else:
                # Non-retryable error
                print(f"❌ API error: {e}")
                return None
    
    return None

# Enhanced query analysis
def analyze_user_intent(user_input: str):
    prompt = f"""
You are an intelligent query analyzer for a book recommendation system.

Analyze the user's query and determine:
1. **search_type**: 
   - "exact" if user is looking for specific books/series by name (e.g., "Harry Potter", "Lord of the Rings", "Naruto manga", "The Great Gatsby")
   - "thematic" if user wants books with similar themes/content/genres (e.g., "books like Harry Potter", "fantasy with magic", "romance novels", "love lesson books", "children books", "science fiction", "mystery novels")

2. **keywords**: Extract 3-5 relevant keywords for search that capture the theme/genre/topic
3. **numberOfBooks**: How many books to return (look for numbers like "5 books", "give me 10", etc. Default: 3)
4. **confidence**: How confident you are about the search_type (0.0-1.0)

### Important Guidelines:
- If user asks for books "about", "related to", "on", or mentions genres/categories → "thematic"
- If user mentions specific book titles or series names → "exact"
- For thematic searches, focus on genre, theme, and content keywords
- For exact searches, use the book/series name as keywords

### Examples:
- "Harry Potter" → search_type: "exact", keywords: ["Harry Potter"]
- "books like Harry Potter" → search_type: "thematic", keywords: ["fantasy", "magic", "wizards", "adventure", "young adult"]
- "love lesson books" → search_type: "thematic", keywords: ["love", "romance", "relationships", "lessons", "emotional growth"]
- "children books" → search_type: "thematic", keywords: ["children", "kids", "young readers", "picture books", "educational"]
- "give me 5 books related to love lesson" → search_type: "thematic", keywords: ["love", "romance", "relationships", "lessons", "personal growth"], numberOfBooks: 5
- "science fiction novels" → search_type: "thematic", keywords: ["science fiction", "sci-fi", "technology", "future", "space"]
- "The Great Gatsby" → search_type: "exact", keywords: ["The Great Gatsby"]

### User Input: 
"{user_input}"

### Output (JSON only):
{{
  "search_type": "exact" or "thematic",
  "keywords": ["keyword1", "keyword2", ...],
  "numberOfBooks": number,
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation"
}}
"""

    try:
        content = call_llm_with_retry(prompt)
        
        if content:
            # Clean JSON response
            json_str = content.replace("```json", "").replace("```", "").strip()
            parsed = json.loads(json_str)
            
            print(f"🧠 Query Analysis: {parsed['search_type']} search (confidence: {parsed['confidence']:.2f})")
            print(f"💡 Reasoning: {parsed['reasoning']}")
            print(f"🔍 Keywords: {parsed['keywords']}")
            
            return parsed
        else:
            # Fallback to enhanced local analysis when API is unavailable
            print("🔄 Using local analysis (API unavailable)")
            return analyze_user_intent_fallback(user_input)
            
    except Exception as e:
        print(f"❌ Error parsing LLM response: {e}")
        print("🔄 Using local analysis fallback")
        return analyze_user_intent_fallback(user_input)

def analyze_user_intent_fallback(user_input: str):
    """Enhanced fallback logic when LLM API is unavailable"""
    user_lower = user_input.lower()
    
    # Extract number if mentioned
    number_match = re.search(r'\b(\d+)\s*books?\b', user_lower)
    num_books = int(number_match.group(1)) if number_match else 3
    
    # Check for thematic indicators
    thematic_indicators = [
        "like", "similar to", "books about", "related to", "genre", "type of",
        "recommend", "suggest", "books on", "novels about", "stories about",
        "love", "romance", "children", "kids", "fantasy", "sci-fi", "mystery",
        "horror", "thriller", "adventure", "biography", "self-help", "business"
    ]
    
    # Check for exact book/series names (common ones)
    exact_indicators = [
        "harry potter", "lord of the rings", "naruto", "one piece", "game of thrones",
        "hunger games", "twilight", "fifty shades", "the great gatsby", "to kill a mockingbird",
        "pride and prejudice", "1984", "animal farm", "sherlock holmes"
    ]
    
    if any(indicator in user_lower for indicator in thematic_indicators):
        search_type = "thematic"
        # Extract meaningful keywords for thematic search
        words = user_input.lower().replace("books", "").replace("novels", "").replace("stories", "").split()
        keywords = [word for word in words if len(word) > 2 and word not in ["give", "me", "recommend", "suggest", "related", "about"]][:5]
    elif any(indicator in user_lower for indicator in exact_indicators):
        search_type = "exact"
        keywords = user_input.split()
    else:
        # Default heuristic: short phrases likely exact, longer descriptive phrases likely thematic
        if len(user_input.split()) <= 2 and not any(word in user_lower for word in ["books", "novels", "stories"]):
            search_type = "exact"
            keywords = user_input.split()
        else:
            search_type = "thematic"
            words = user_input.lower().replace("books", "").replace("novels", "").split()
            keywords = [word for word in words if len(word) > 2][:5]
    
    return {
        "search_type": search_type,
        "keywords": keywords if keywords else user_input.split(),
        "numberOfBooks": num_books,
        "confidence": 0.6,
        "reasoning": "Fallback analysis using keyword detection"
    }

# Generate natural language response with fallback
def generate_response(user_query: str, search_results: list, search_type: str):
    if not search_results:
        return "❌ No books found matching your criteria."
    
    if search_type == "exact":
        context = "\n\n".join([
            f"Title: {row[1]}\nAuthor(s): {row[2]}\nISBN: {row[0]}\nSimilarity: {row[4]:.3f}\nExcerpt: {row[3][:200]}..."
            for row in search_results
        ])
        prompt_type = "exact books matching"
    else:
        context = "\n\n".join([
            f"Title: {row[0]}\nAuthor(s): {row[1]}\nExcerpt: {row[2][:200]}..."
            for row in search_results
        ])
        prompt_type = "thematically similar books for"
    
    prompt = f"""You are a helpful book recommendation assistant.

The user searched for: "{user_query}"
Search type: {search_type}

I found these {prompt_type} the user's query:

{context}

Provide a helpful, natural response that:
1. Acknowledges what the user was looking for
2. Presents the books in an organized way
3. Explains why these books match their request
4. Suggests what they might enjoy about these books

Be conversational and helpful:
"""

    try:
        content = call_llm_with_retry(prompt)
        
        if content:
            return content
        else:
            # Fallback response when API is unavailable
            return generate_fallback_response(user_query, search_results, search_type)
            
    except Exception as e:
        print(f"❌ Error generating response: {e}")
        return generate_fallback_response(user_query, search_results, search_type)

def generate_fallback_response(user_query: str, search_results: list, search_type: str):
    """Generate a basic response when LLM API is unavailable"""
    if search_type == "exact":
        response = f"📚 Found {len(search_results)} books matching '{user_query}':\n\n"
        for i, (isbn, title, author, content, similarity) in enumerate(search_results, 1):
            response += f"{i}. **{title}** by {author}\n"
            response += f"   📖 Similarity: {similarity:.1%}\n"
            response += f"   📄 Preview: {content[:150]}...\n\n"
    else:
        response = f"🎨 Found {len(search_results)} books with themes similar to '{user_query}':\n\n"
        for i, (title, author, content, similarity) in enumerate(search_results, 1):
            response += f"{i}. **{title}** by {author}\n"
            response += f"   📖 Similarity: {similarity:.1%}\n"
            response += f"   📄 Preview: {content[:150]}...\n\n"
    
    response += "💡 These books were selected based on semantic similarity to your search terms."
    return response

# Main application logic
def main():
    print("📚 Welcome to Smart Semantic Book Finder (BERT-based)!")
    print("💡 I can help you find specific books or discover new ones with similar themes")
    print("🤖 Using BERT-base-uncased model for semantic search")
    print("💭 Examples:")
    print("   - 'Harry Potter' → Find Harry Potter books")
    print("   - 'books like Harry Potter' → Find fantasy books with similar themes")
    print("   - 'romance novels' → Find romance-themed books")
    print("🚪 Type 'exit' or 'end' to quit")
    print("-" * 60)
    
    while True:
        query = input("\n🔍 What books are you looking for? ").strip()
        
        if query.lower() in ['exit', 'end']:
            print("👋 Thank you for using Smart Semantic Book Finder! Goodbye!")
            break
            
        if not query:
            print("⚠️ Please enter a search query or 'exit' to quit.")
            continue
            
        try:
            # Analyze user intent
            intent = analyze_user_intent(query)
            
            # Perform appropriate search
            if intent["search_type"] == "exact":
                print("🎯 Performing exact book search...")
                results = exact_book_search(query, top_k=intent["numberOfBooks"])
                
                if results:
                    print(f"📚 Found {len(results)} matching books:")
                    for i, (isbn, title, author, content, similarity) in enumerate(results, 1):
                        print(f"   {i}. {title} by {author} (similarity: {similarity:.3f})")
                
            else:  # thematic search
                print("🎨 Performing thematic search...")
                results = thematic_search(intent["keywords"], top_k=intent["numberOfBooks"])
                
                if results:
                    print(f"📚 Found {len(results)} thematically similar books:")
                    for i, (title, author, content, similarity) in enumerate(results, 1):
                        print(f"   {i}. {title} by {author} (similarity: {similarity:.3f})")
            
            if not results:
                print("❌ No books found. Try a different search term.")
                continue
            
            # Generate AI response
            print("\n💬 Generating personalized recommendation...")
            ai_response = generate_response(query, results, intent["search_type"])
            print("\n🤖 AI Recommendation:\n")
            print(ai_response)
            print("-" * 60)
            
        except Exception as e:
            print(f"❌ An error occurred: {e}")
            print("Please try again or type 'exit' to quit.")

if __name__ == "__main__":
    main()
