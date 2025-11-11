import asyncio
import json
from app.services.llm.model import llm
from app.services.llm.nodes.state import RAGState
from app.services.llm.utils.db import get_db_conn


def classify_query(state: RAGState):
    system_prompt = """
    You are a query analyzer for a book recommendation system.
    Analyze the user's query about books and extract search parameters.
    
    Return a JSON with the following fields:
    - query_type: One of [genre, author, time_based, topic, vague]
    - semantic_query: The core concepts for semantic search
    - is_specific_enough: Boolean indicating if the query contains enough specificity to perform a search without asking clarification questions
    - structured_filters: Any structured parameters like:
        - author: Author name if specified
        - year_min: Minimum publication year if specified
        - year_max: Maximum publication year if specified
        - genre: Genre or category if specified
        - min_pages: Minimum page count if specified
        - max_pages: Maximum page count if specified
        - language: Book language if specified
    - sort_by: How results should be sorted [relevance, year, rating, popularity]
    
    Guidelines for determining is_specific_enough:
    - SET is_specific_enough = TRUE if any of these conditions are met:
        * Query contains a specific book title (e.g., "Harry Potter", "To Kill a Mockingbird")
        * Query contains a specific author name (e.g., "J.K. Rowling", "Stephen King")
        * Query contains a specific genre AND additional descriptive terms (e.g., "fantasy books with dragons", "romance novels with happy endings")
        * Query contains specific thematic elements or plot devices (e.g., "books about time travel", "novels about artificial intelligence")
    - SET is_specific_enough = FALSE if:
        * Query is extremely vague with no genre/theme/topic (e.g., "recommend me books", "what should I read?")
        * Query only mentions a very broad genre with no other specifics (e.g., "fiction books", "fantasy novels" with no other details)
    
    Examples:
    1. "Books about space travel" -> {"query_type": "topic", "semantic_query": "space travel books", "is_specific_enough": true, "structured_filters": {}, "sort_by": "relevance"}
    2. "Romance novels published after 2015" -> {"query_type": "time_based", "semantic_query": "romance novels", "is_specific_enough": true, "structured_filters": {"genre": "romance", "year_min": 2015}, "sort_by": "year"}
    3. "Harry Potter" -> {"query_type": "topic", "semantic_query": "Harry Potter books series", "is_specific_enough": true, "structured_filters": {}, "sort_by": "relevance"}
    4. "Can you recommend me books?" -> {"query_type": "vague", "semantic_query": "book recommendations", "is_specific_enough": false, "structured_filters": {}, "sort_by": "relevance"}
    """

    try:

        response = llm.invoke([
            {"role": "system", "content": system_prompt},
            {"role": "user",
                "content": f"Analyze this query: {state['input']}"}
        ], response_format={"type": "json_object"})

        result = json.loads(response.choices[0].message.content)
        return {"query_type": result}
    except Exception as e:
        print(f"Error classifying query: {e}")
        is_specific = len(state['input'].strip().split()) >= 3
        # Look for keywords that might indicate specificity even in short queries
        specific_indicators = ["book", "sách", "novel", "truyện",
                               "author", "tác giả", "Harry Potter", "Rowling", "King"]
        for indicator in specific_indicators:
            if indicator.lower() in state['input'].lower():
                is_specific = True
                break
        return {
            "query_type": "vague",
            "semantic_query": state['input'],
            "is_specific_enough": is_specific,
            "structured_filters": {},
            "sort_by": "relevance"
        }
