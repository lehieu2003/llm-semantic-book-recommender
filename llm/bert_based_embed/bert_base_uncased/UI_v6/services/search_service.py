import litellm
import json
import re
from flask import current_app

# Corrected imports: make them absolute from the UI_v6 perspective
from utils.db_utils import get_db_conn
from services.embedding_service import get_embedding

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
        1 - (be.embedding <=> %(embedding)s::vector) AS similarity,
        b.description,
        b.thumbnail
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
        # current_app.logger.error(f"Error in exact search: {e}")
        return []
    finally:
        if conn:
            conn.close()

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
        1 - (be.embedding <=> %(embedding)s::vector) AS similarity,
        b.description,
        b.thumbnail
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
        # current_app.logger.error(f"Error in thematic search: {e}")
        return []
    finally:
        if conn:
            conn.close()

def analyze_user_intent(user_input: str):
    prompt = f"""
Analyze the user's query for a book recommendation system.
Determine:
1. search_type: "exact" or "thematic".
2. keywords: 3-5 relevant keywords.
3. numberOfBooks: Default 3.
4. confidence: 0.0-1.0.

Guidelines:
- "about", "related to", genres -> "thematic"
- Specific titles/series -> "exact"

Examples:
- "Harry Potter" -> exact, ["Harry Potter"]
- "books like Harry Potter" -> thematic, ["fantasy", "magic", "young adult"]

User Input: 
"{user_input}"

Output (JSON only):
{{ "search_type": "", "keywords": [], "numberOfBooks": 3, "confidence": 0.0, "reasoning": "" }}
""" # Simplified prompt for brevity

    try:
        litellm.api_key = current_app.config.get('LITELLM_API_KEY')
        generation_model = current_app.config.get('GENERATION_MODEL')
        
        response = litellm.completion(
            model=generation_model,
            messages=[{"role": "user", "content": prompt}]
        )
        
        content = response.choices[0].message.content # Corrected access to content
        json_str = content.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(json_str)
        
        print(f"🧠 Query Analysis: {parsed.get('search_type')} search (confidence: {parsed.get('confidence', 0.0):.2f})")
        print(f"💡 Reasoning: {parsed.get('reasoning')}")
        print(f"🔍 Keywords: {parsed.get('keywords')}")
        
        return parsed
    except Exception as e:
        print(f"❌ Error analyzing intent: {e}")
        # current_app.logger.error(f"Error analyzing intent: {e}")
        user_lower = user_input.lower()
        number_match = re.search(r'\b(\d+)\s*books?\b', user_lower)
        num_books = int(number_match.group(1)) if number_match else 3
        
        thematic_indicators = ["like", "similar to", "books about", "related to", "genre", "type of", "recommend", "suggest"]
        
        if any(indicator in user_lower for indicator in thematic_indicators):
            search_type = "thematic"
            keywords = [word for word in user_input.lower().split() if len(word) > 2 and word not in ["give", "me"]][:5]
        else:
            search_type = "exact"
            keywords = user_input.split()
        
        return {
            "search_type": search_type,
            "keywords": keywords if keywords else user_input.split(),
            "numberOfBooks": num_books,
            "confidence": 0.5, # Lower confidence for fallback
            "reasoning": "Fallback analysis due to LLM error"
        }

def generate_response(user_query: str, search_results: list, search_type: str):
    if not search_results:
        return "❌ No books found matching your criteria."
    
    # Simplified context and prompt for brevity
    context_items = [] 
    if search_type == "exact":
        for row in search_results:
            context_items.append(f"Title: {row[1]}, Author(s): {row[2]}, Similarity: {row[4]:.3f}")
        prompt_type = "exact books matching"
    else: # thematic
        for row in search_results:
            context_items.append(f"Title: {row[0]}, Author(s): {row[1]}")
        prompt_type = "thematically similar books for"
    
    context = "\n".join(context_items)

    prompt = f"""You are a book recommendation assistant.
User searched for: "{user_query}"
Search type: {search_type}
Found these {prompt_type}:
{context}

Provide a helpful, natural response. Use bullet points for books. Example:
I found some great recommendations:
* **Book Title 1**: Why it matches.
""" # Simplified prompt

    try:
        litellm.api_key = current_app.config.get('LITELLM_API_KEY')
        generation_model = current_app.config.get('GENERATION_MODEL')

        response = litellm.completion(
            model=generation_model,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content # Corrected access to content
    except Exception as e:
        print(f"❌ Error generating response: {e}")
        # current_app.logger.error(f"Error generating response: {e}")
        # Fallback response construction
        if search_results:
            book_list_str = "\n".join([f"* **{res[1] if search_type == 'exact' else res[0]}**" for res in search_results])
            return f"I found these books for you:\n{book_list_str}"
        return "Found some books for you, but couldn't generate a detailed response."
