"""
Embedding service for handling BERT embeddings and AI generation
"""
import os
import re
import json
import litellm
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# BERT model configuration
BERT_MODEL_NAME = "bert-base-uncased"

# LLM model for generation
litellm.api_key = os.getenv("LITELLM_API_KEY")
GENERATION_MODEL = "gemini/gemini-2.0-flash"

# Global variable to hold the BERT model
bert_model = None

def initialize_embedding_model(model_name: str = "bert-base-uncased"):
    """Initialize the BERT embedding model."""
    global bert_model
    try:
        print(f"🤖 Loading BERT model: {model_name}")
        bert_model = SentenceTransformer(model_name)
        print("✅ BERT model loaded successfully")
        return True
    except Exception as e:
        print(f"❌ Error loading BERT model: {e}")
        return False

# Initialize BERT model globally (fallback)
if bert_model is None:
    initialize_embedding_model(BERT_MODEL_NAME)

def get_embedding(text: str):
    """Generate embedding for user input using BERT."""
    global bert_model
    if bert_model is None:
        print("⚠️ BERT model not initialized, initializing now...")
        if not initialize_embedding_model(BERT_MODEL_NAME):
            return None
    
    try:
        embedding = bert_model.encode([text], convert_to_tensor=False, show_progress_bar=False)
        return embedding[0].tolist()
    except Exception as e:
        print(f"❌ Error generating embedding: {e}")
        return None

def analyze_user_intent(user_input: str):
    """Enhanced query analysis to determine search type and extract keywords."""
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
- If user asks for books "about", "related to", "on", or mentions genres/categories -> "thematic"
- If user mentions specific book titles or series names -> "exact"
- For thematic searches, focus on genre, theme, and content keywords
- For exact searches, use the book/series name as keywords

### Examples:
- "Harry Potter" -> search_type: "exact", keywords: ["Harry Potter"]
- "books like Harry Potter" -> search_type: "thematic", keywords: ["fantasy", "magic", "wizards", "adventure", "young adult"]
- "love lesson books" -> search_type: "thematic", keywords: ["love", "romance", "relationships", "lessons", "emotional growth"]
- "children books" -> search_type: "thematic", keywords: ["children", "kids", "young readers", "picture books", "educational"]
- "give me 5 books related to love lesson" -> search_type: "thematic", keywords: ["love", "romance", "relationships", "lessons", "personal growth"], numberOfBooks: 5
- "science fiction novels" -> search_type: "exact", keywords: ["science fiction", "sci-fi", "technology", "future", "space"]
- "The Great Gatsby" -> search_type: "exact", keywords: ["The Great Gatsby"]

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
        response = litellm.completion(
            model=GENERATION_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        
        content = response.choices[0].message["content"]
        # Clean JSON response
        json_str = content.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(json_str)
        
        print(f"🧠 Query Analysis: {parsed['search_type']} search (confidence: {parsed['confidence']:.2f})")
        print(f"💡 Reasoning: {parsed['reasoning']}")
        print(f"🔍 Keywords: {parsed['keywords']}")
        
        return parsed
    except Exception as e:
        print(f"❌ Error analyzing intent: {e}")
        # Enhanced fallback logic
        user_lower = user_input.lower()
        
        # Extract number if mentioned
        import re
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

def generate_response(user_query: str, search_results: list, search_type: str):
    """Generate natural language response using LLM."""
    # Add debugging information
    print(f"🔍 Search results count: {len(search_results)}")
    if search_results:
        print(f"🔄 First result structure: {search_results[0] if search_results else 'None'}")
        print(f"🔄 First result length: {len(search_results[0]) if search_results and search_results[0] else 0}")
    
    if not search_results:
        return "Xin lỗi, tôi không tìm thấy sách nào phù hợp với yêu cầu của bạn. Bạn có thể thử tìm kiếm với từ khóa khác không?"
    
    # Validate search results structure
    try:
        if search_type == "exact":
            # Validate exact search result structure
            for i, row in enumerate(search_results):
                if not row or len(row) < 6:
                    print(f"⚠️ Invalid exact search result at index {i}: {row}")
                    search_results = [r for r in search_results if r and len(r) >= 6]
                    break
            
            if not search_results:
                return "Xin lỗi, tôi không tìm thấy sách nào phù hợp với yêu cầu của bạn."
            
            context = "\n\n".join([
                f"Title: {row[1]}\nAuthor(s): {row[2]}\nISBN: {row[0]}\nSimilarity: {row[4]:.3f}\nDescription: {row[5][:300] if row[5] else 'No description available'}...\nExcerpt: {row[3][:200]}..."
                for row in search_results if row and len(row) >= 6
            ])
            prompt_type = "exact books matching"
        else:  # thematic search
            # Validate thematic search result structure
            for i, row in enumerate(search_results):
                if not row or len(row) < 5:
                    print(f"⚠️ Invalid thematic search result at index {i}: {row}")
                    search_results = [r for r in search_results if r and len(r) >= 5]
                    break
            
            if not search_results:
                return "Xin lỗi, tôi không tìm thấy sách nào phù hợp với yêu cầu của bạn."
            
            context = "\n\n".join([
                f"Title: {row[0]}\nAuthor(s): {row[1]}\nDescription: {row[4][:300] if row[4] else 'No description available'}...\nExcerpt: {row[2][:200]}..."
                for row in search_results if row and len(row) >= 5
            ])
            prompt_type = "thematically similar books for"
        
        if not context:
            return "Xin lỗi, tôi không tìm thấy sách nào phù hợp với yêu cầu của bạn."
        
    except Exception as e:
        print(f"❌ Error processing search results: {e}")
        return "Xin lỗi, có lỗi xảy ra khi xử lý kết quả tìm kiếm. Vui lòng thử lại."
    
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

IMPORTANT FORMATTING GUIDELINES:
- Use bullet points with single asterisks (*) for lists
- Use **bold** for book titles and important points
- Use clear paragraph breaks
- Keep explanations conversational but structured
- Each book recommendation should be a separate bullet point
- Format like this example:

I found some great recommendations for you! Here are the books that match your request:

* **Book Title 1**: Brief description of why this book matches and what you might enjoy about it.

* **Book Title 2**: Brief description of why this book matches and what you might enjoy about it.

These books share similar themes of [common themes] which should appeal to fans of [user's request].

Be conversational and helpful:
"""

    try:
        response = litellm.completion(
            model=GENERATION_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message["content"]
    except Exception as e:
        print(f"❌ Error generating response: {e}")
        return "Found some books for you, but couldn't generate a detailed response."
