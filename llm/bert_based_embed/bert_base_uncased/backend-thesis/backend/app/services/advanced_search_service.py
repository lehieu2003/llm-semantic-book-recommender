"""
Advanced Search Service

This service provides advanced search capabilities including semantic search,
keyword search, and hybrid search combining both approaches.
"""

import time
import psycopg
import numpy as np
from typing import List, Dict, Optional, Tuple, Any
import logging
from datetime import datetime

from app.core.config import settings
from app.services.embedding_service import embedding_service

logger = logging.getLogger(__name__)

class AdvancedSearchService:
    """
    Service for advanced search operations including semantic and hybrid search.
    """
    
    def __init__(self):
        self.embedding_service = embedding_service
    
    def get_db_conn(self):
        """Get database connection."""
        try:
            return psycopg.connect(
                host=settings.DB_HOST,
                dbname=settings.DB_NAME,
                user=settings.DB_USER,
                password=settings.DB_PASS,
                port=settings.DB_PORT
            )
        except Exception as e:
            logger.error(f"❌ Error connecting to DB: {e}")
            return None
            
    async def hybrid_search(
        self, 
        semantic_query: str,
        filters: Dict[str, Any] = None,
        sort_by: str = "relevance",
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Hybrid search combining semantic similarity with structured filters.
        
        Args:
            semantic_query: The semantic search terms
            filters: Dictionary of structured filters:
                - author: Author name filter
                - year_min: Minimum publication year
                - year_max: Maximum publication year
                - genre: Genre or category
                - min_pages: Minimum page count
                - max_pages: Maximum page count
                - language: Book language
            sort_by: How to sort results (relevance, year, rating, popularity)
            limit: Maximum number of results to return
            
        Returns:
            Dictionary with books and search metadata
        """
        filters = filters or {}
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            start_time = time.time()
            
            # Get embedding for semantic search
            query_embedding = await self.embedding_service.get_embedding(semantic_query)
            if not query_embedding:
                return {"success": False, "error": "Failed to generate query embedding"}
            
            # Start building the query
            query = """
            SELECT 
                b.*,
                1 - (e.embedding <=> %s::vector) as similarity_score
            FROM books b
            JOIN book_embeddings_v2 e ON b.isbn13 = e.isbn13
            WHERE 1=1
            """
            
            params = [query_embedding]
            
            # Add filters
            if filters.get("author"):
                query += " AND b.authors ILIKE %s"
                params.append(f"%{filters['author']}%")
                
            if filters.get("year_min"):
                query += " AND b.published_year >= %s"
                params.append(int(filters["year_min"]))
                
            if filters.get("year_max"):
                query += " AND b.published_year <= %s"
                params.append(int(filters["year_max"]))
            
            if filters.get("genre"):
                query += " AND (b.categories ILIKE %s OR b.simple_categories ILIKE %s)"
                params.append(f"%{filters['genre']}%")
                params.append(f"%{filters['genre']}%")
                
            if filters.get("min_pages"):
                query += " AND CAST(b.page_count AS INTEGER) >= %s"
                params.append(int(filters["min_pages"]))
                
            if filters.get("max_pages"):
                query += " AND CAST(b.page_count AS INTEGER) <= %s"
                params.append(int(filters["max_pages"]))
                
            if filters.get("language"):
                query += " AND b.language_code = %s"
                params.append(filters["language"])
            
            # Add sorting
            if sort_by == "year":
                query += " ORDER BY b.published_year DESC, similarity_score DESC"
            elif sort_by == "rating":
                query += " ORDER BY b.average_rating DESC, similarity_score DESC"
            elif sort_by == "popularity":
                query += " ORDER BY b.ratings_count DESC, similarity_score DESC"
            else:  # Default to relevance
                query += " ORDER BY similarity_score DESC"
            
            query += f" LIMIT {limit}"
            
            # Execute query
            with conn.cursor() as cur:
                cur.execute(query, params)
                results = cur.fetchall()
                
                # Get column names
                column_names = [desc[0] for desc in cur.description]
                similarity_score_index = column_names.index('similarity_score')
                
            # Process results
            books = []
            for book in results:
                book_dict = {}
                for i, col in enumerate(column_names):
                    if i < len(book):
                        book_dict[col] = book[i]
                books.append(book_dict)
                
            execution_time = time.time() - start_time
            
            return {
                "success": True,
                "books": books,
                "total_results": len(books),
                "search_type": "hybrid",
                "execution_time": execution_time,
                "filters_applied": filters
            }
                
        except Exception as e:
            logger.error(f"Hybrid search error: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def semantic_search(
        self, 
        query: str, 
        limit: int = 10,
        threshold: float = 0.5,
        category_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Perform semantic search on books using embeddings.
        
        Args:
            query: Search query
            limit: Maximum number of results
            threshold: Minimum similarity threshold (0.0 to 1.0)
            category_filter: Optional category to filter by
            
        Returns:
            List of book results with similarity scores
        """
        try:
            # Generate query embedding
            query_embedding = await self.embedding_service.get_embedding(query)
            if not query_embedding:
                logger.warning("Failed to generate query embedding")
                return []
            
            # Get book embeddings from database
            book_embeddings = await self._get_book_embeddings(category_filter)
            if not book_embeddings:
                logger.warning("No book embeddings found in database")
                return []
            
            # Calculate similarities
            similarities = []
            for book_data in book_embeddings:
                if book_data.get('embedding'):
                    similarity = self.embedding_service.cosine_similarity(
                        query_embedding, 
                        book_data['embedding']
                    )
                    
                    if similarity >= threshold:
                        result = {
                            'isbn13': book_data['isbn13'],
                            'title': book_data['title'],
                            'authors': book_data['authors'],
                            'description': book_data['description'],
                            'thumbnail': book_data['thumbnail'],
                            'average_rating': book_data['average_rating'],
                            'ratings_count': book_data['ratings_count'],
                            'published_year': book_data['published_year'],
                            'categories': book_data['categories'],
                            'similarity_score': similarity,
                            'search_type': 'semantic'
                        }
                        similarities.append(result)
            
            # Sort by similarity and return top results
            similarities.sort(key=lambda x: x['similarity_score'], reverse=True)
            return similarities[:limit]
            
        except Exception as e:
            logger.error(f"❌ Error in semantic search: {e}")
            return []
    
    async def keyword_search(
        self,
        query: str,
        limit: int = 10,
        category_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Perform traditional keyword search.
        
        Args:
            query: Search query
            limit: Maximum number of results
            category_filter: Optional category to filter by
            
        Returns:
            List of book results with relevance scores
        """
        conn = self.get_db_conn()
        if not conn:
            return []
        
        try:
            with conn.cursor() as cur:
                # Build the base query
                base_query = """
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, published_year, categories,
                           (
                               CASE 
                                   WHEN LOWER(title) LIKE LOWER(%s) THEN 5
                                   WHEN LOWER(authors) LIKE LOWER(%s) THEN 4
                                   WHEN LOWER(description) LIKE LOWER(%s) THEN 2
                                   WHEN LOWER(categories) LIKE LOWER(%s) THEN 3
                                   ELSE 1
                               END
                           ) as relevance_score
                    FROM books
                    WHERE (
                        LOWER(title) LIKE LOWER(%s)
                        OR LOWER(authors) LIKE LOWER(%s)
                        OR LOWER(description) LIKE LOWER(%s)
                        OR LOWER(categories) LIKE LOWER(%s)
                    )
                """
                
                params = [f'%{query}%'] * 8
                
                # Add category filter if specified
                if category_filter:
                    base_query += " AND LOWER(categories) LIKE LOWER(%s)"
                    params.append(f'%{category_filter}%')
                
                base_query += " ORDER BY relevance_score DESC LIMIT %s"
                params.append(limit)
                
                cur.execute(base_query, params)
                results = []
                
                for row in cur.fetchall():
                    isbn13, title, authors, description, thumbnail, avg_rating, ratings_count, pub_year, categories, score = row
                    
                    result = {
                        'isbn13': isbn13,
                        'title': title,
                        'authors': authors,
                        'description': description or 'Không có mô tả',
                        'thumbnail': thumbnail,
                        'average_rating': float(avg_rating) if avg_rating else 0.0,
                        'ratings_count': ratings_count or 0,
                        'published_year': pub_year,
                        'categories': categories,
                        'relevance_score': score / 5.0,  # Normalize to 0-1
                        'search_type': 'keyword'
                    }
                    results.append(result)
                
                return results
                
        except Exception as e:
            logger.error(f"❌ Error in keyword search: {e}")
            return []
        finally:
            conn.close()
    
    async def hybrid_combined_search(
        self,
        query: str,
        limit: int = 10,
        semantic_weight: float = 0.6,
        keyword_weight: float = 0.4,
        category_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Combine semantic and keyword search with weighted scoring.
        
        Args:
            query: Search query
            limit: Maximum number of results
            semantic_weight: Weight for semantic search results (0.0 to 1.0)
            keyword_weight: Weight for keyword search results (0.0 to 1.0)
            category_filter: Optional category to filter by
            
        Returns:
            List of book results with combined scores
        """
        try:
            # Normalize weights
            total_weight = semantic_weight + keyword_weight
            if total_weight > 0:
                semantic_weight = semantic_weight / total_weight
                keyword_weight = keyword_weight / total_weight
            
            # Perform both searches
            semantic_results = await self.semantic_search(
                query, limit * 2, category_filter=category_filter
            )
            keyword_results = await self.keyword_search(
                query, limit * 2, category_filter=category_filter
            )
            
            # Combine results
            combined_scores = {}
            
            # Add semantic scores
            for result in semantic_results:
                isbn13 = result['isbn13']
                combined_scores[isbn13] = {
                    **result,
                    'final_score': result['similarity_score'] * semantic_weight,
                    'semantic_score': result['similarity_score'],
                    'keyword_score': 0.0,
                    'search_type': 'hybrid'
                }
            
            # Add keyword scores
            for result in keyword_results:
                isbn13 = result['isbn13']
                keyword_score = result['relevance_score'] * keyword_weight
                
                if isbn13 in combined_scores:
                    # Book found in both searches
                    combined_scores[isbn13]['final_score'] += keyword_score
                    combined_scores[isbn13]['keyword_score'] = result['relevance_score']
                else:
                    # Book only found in keyword search
                    combined_scores[isbn13] = {
                        **result,
                        'final_score': keyword_score,
                        'semantic_score': 0.0,
                        'keyword_score': result['relevance_score'],
                        'search_type': 'hybrid'
                    }
            
            # Sort by final score and return top results
            final_results = list(combined_scores.values())
            final_results.sort(key=lambda x: x['final_score'], reverse=True)
            
            return final_results[:limit]
            
        except Exception as e:
            logger.error(f"❌ Error in hybrid search: {e}")
            return []
    
    async def _get_book_embeddings(self, category_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get book data with embeddings from database.
        
        Args:
            category_filter: Optional category to filter by
            
        Returns:
            List of book data with embeddings
        """
        conn = self.get_db_conn()
        if not conn:
            return []
        
        try:
            with conn.cursor() as cur:
                # Base query to get books with embeddings
                query = """
                    SELECT b.isbn13, b.title, b.authors, b.description, b.thumbnail,
                           b.average_rating, b.ratings_count, b.published_year, b.categories, 
                           be.embedding
                    FROM books b
                    JOIN book_embeddings_bert_base be ON b.isbn13 = be.book_isbn13
                    WHERE be.chunk_sequence = 0
                """
                
                params = []
                
                # Add category filter if specified
                if category_filter:
                    query += " AND LOWER(categories) LIKE LOWER(%s)"
                    params.append(f'%{category_filter}%')
                
                cur.execute(query, params)
                
                results = []
                for row in cur.fetchall():
                    isbn13, title, authors, description, thumbnail, avg_rating, ratings_count, pub_year, categories, embedding_str = row
                    
                    # Parse embedding
                    embedding = None
                    if embedding_str:
                        try:
                            # Try to parse as JSON or Python literal
                            if embedding_str.startswith('['):
                                embedding = eval(embedding_str)  # Safe for list literals
                            else:
                                # If stored as comma-separated values
                                embedding = [float(x.strip()) for x in embedding_str.split(',')]
                        except Exception as e:
                            logger.warning(f"Failed to parse embedding for book {isbn13}: {e}")
                            continue
                    
                    if embedding:
                        book_data = {
                            'isbn13': isbn13,
                            'title': title,
                            'authors': authors,
                            'description': description or 'Không có mô tả',
                            'thumbnail': thumbnail,
                            'average_rating': float(avg_rating) if avg_rating else 0.0,
                            'ratings_count': ratings_count or 0,
                            'published_year': pub_year,
                            'categories': categories,
                            'embedding': embedding
                        }
                        results.append(book_data)
                
                return results
                
        except Exception as e:
            logger.error(f"❌ Error getting book embeddings: {e}")
            return []
        finally:
            conn.close()
    
    async def generate_and_store_embeddings(self, batch_size: int = 50) -> Dict[str, Any]:
        """
        Generate embeddings for books that don't have them and store in database.
        
        Args:
            batch_size: Number of books to process in each batch
            
        Returns:
            Statistics about the embedding generation process
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get books without embeddings
                cur.execute("""
                    SELECT isbn13, title, authors, description
                    FROM books 
                    WHERE embedding IS NULL OR embedding = ''
                    LIMIT %s
                """, (batch_size,))
                
                books = cur.fetchall()
                if not books:
                    return {"success": True, "message": "All books already have embeddings", "processed": 0}
                
                # Generate embeddings
                texts = []
                book_ids = []
                
                for book in books:
                    isbn13, title, authors, description = book
                    # Combine title, authors and description for embedding
                    text = f"{title or ''} {authors or ''} {description or ''}".strip()
                    texts.append(text)
                    book_ids.append(isbn13)
                
                # Generate embeddings in batch
                embeddings = await self.embedding_service.get_embeddings_batch(texts)
                
                # Store embeddings in database
                successful_updates = 0
                for i, embedding in enumerate(embeddings):
                    if embedding:
                        try:
                            cur.execute("""
                                UPDATE books 
                                SET embedding = %s, updated_at = %s
                                WHERE isbn13 = %s
                            """, (str(embedding), datetime.now(), book_ids[i]))
                            successful_updates += 1
                        except Exception as e:
                            logger.error(f"Failed to update embedding for book {book_ids[i]}: {e}")
                
                conn.commit()
                
                return {
                    "success": True,
                    "processed": len(books),
                    "successful_updates": successful_updates,
                    "failed_updates": len(books) - successful_updates
                }
                
        except Exception as e:
            logger.error(f"❌ Error generating embeddings: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
            
    async def semantic_search_by_embedding(
        self, 
        embedding: List[float], 
        limit: int = 10, 
        threshold: float = 0.5
    ) -> List[Dict[str, Any]]:
        """
        Direct semantic search using pre-generated embeddings.
        Useful for chat-based recommendations where we already have embeddings.

        Args:
            embedding: Pre-generated embedding vector
            limit: Maximum number of results
            threshold: Minimum similarity threshold (0-1)
            
        Returns:
            List of books with similarity scores
        """
        try:
            if not embedding:
                logger.error("No embedding provided for search")
                return []

            # Convert embedding to format suitable for database query
            embedding_str = '[' + ','.join(map(str, embedding)) + ']'
            
            # Use pgvector for similarity search
            semantic_query = f"""
                SELECT 
                    b.isbn13,
                    b.title,
                    b.title_and_subtitle,
                    b.authors,
                    b.categories,
                    b.simple_categories,
                    b.thumbnail,
                    b.description,
                    b.tagged_description,
                    b.published_year,
                    b.average_rating,
                    b.num_pages,
                    b.ratings_count,
                    1 - (e.embedding <=> %s::vector) as similarity_score
                FROM books b
                JOIN book_embeddings_v2 e ON b.isbn13 = e.isbn13
                WHERE (1 - (e.embedding <=> %s::vector)) >= %s
                ORDER BY similarity_score DESC
                LIMIT %s
            """
            
            conn = self.get_db_conn()
            if not conn:
                return []
                
            try:
                with conn.cursor() as cur:
                    cur.execute(semantic_query, (embedding_str, embedding_str, threshold, limit))
                    results = cur.fetchall()
                    
                    books = []
                    for row in results:
                        book = {
                            "isbn13": row[0],
                            "title": row[1],
                            "title_and_subtitle": row[2],
                            "authors": row[3],
                            "categories": row[4],
                            "simple_categories": row[5],
                            "thumbnail": row[6],
                            "description": row[7],
                            "tagged_description": row[8],
                            "published_year": row[9],
                            "average_rating": float(row[10]) if row[10] and str(row[10]).replace('.', '').isdigit() else None,
                            "num_pages": int(row[11]) if row[11] and str(row[11]).isdigit() else None,
                            "ratings_count": int(row[12]) if row[12] and str(row[12]).isdigit() else None,
                            "similarity_score": float(row[13]),
                            "search_method": "semantic_embedding"
                        }
                        books.append(book)
                        
                    logger.info(f"✅ Embedding-based search found {len(books)} results")
                    return books
                    
            except Exception as e:
                logger.error(f"Database query error in semantic_search_by_embedding: {e}")
                return []
            finally:
                conn.close()
                
        except Exception as e:
            logger.error(f"Error in semantic_search_by_embedding: {e}")
            return []
        finally:
            conn.close()
            
    async def semantic_search_v2(
    self,
    query: str,
    limit: int = 10,
    threshold: float = 0.5,
    category_filter: Optional[str] = None
) -> List[Dict[str, Any]]:
        conn = self.get_db_conn()
        if not conn:
            return []

        try:
            timeStart = time.time()
            query_embedding = await self.embedding_service.get_embedding(query)
            timeEnd = time.time()
            print(f"Time taken to generate query embedding: {timeEnd - timeStart} seconds")
            if not query_embedding:
                logger.warning("❌ Failed to generate query embedding")
                return []

            # Convert list -> pgvector literal
            query_vector = f"[{','.join(str(x) for x in query_embedding)}]"

            with conn.cursor() as cur:
                sql = """
                    SELECT b.isbn13, b.title, b.authors, b.description, b.thumbnail,
                        b.average_rating, b.ratings_count, b.published_year, b.categories,
                        1 - (be.embedding <=> %s::vector) AS similarity_score
                    FROM books b
                    JOIN book_embeddings_v2 be ON b.isbn13 = be.isbn13
                    ORDER BY be.embedding <=> %s::vector
                    LIMIT %s
                """
                params = [query_vector, query_vector, limit]
                cur.execute(sql, params)
                rows = cur.fetchall()

                results = []
                for row in rows:
                    isbn13, title, authors, description, thumbnail, avg_rating, ratings_count, pub_year, categories, similarity = row
                    if similarity >= threshold:
                        results.append({
                            "isbn13": isbn13,
                            "title": title,
                            "authors": authors,
                            "description": description or "Không có mô tả",
                            "thumbnail": thumbnail,
                            "average_rating": float(avg_rating) if avg_rating else 0.0,
                            "ratings_count": ratings_count or 0,
                            "published_year": pub_year,
                            "categories": categories,
                            "similarity_score": float(similarity),
                            "search_type": "semantic_pgvector"
                        })

                return results

        except Exception as e:
            logger.error(f"❌ Error in semantic_search_v2: {e}")
            return []
        finally:
            conn.close()


# Global instance
advanced_search_service = AdvancedSearchService()

def get_advanced_search_service() -> AdvancedSearchService:
    """Dependency injection for AdvancedSearchService."""
    return advanced_search_service

import asyncio

if __name__ == "__main__":
    async def main():
        service = get_advanced_search_service()
        query = "classic detective fiction, murder mystery, whodunit, country house, hidden body, house guests, police investigation, play adaptation"
        results = await service.semantic_search_v2(query=query, limit=5, threshold=0.6)
        for r in results:
            print(f"{r['similarity_score']:.3f} | {r['title']} ({r['authors']})")
            print(f"    ISBN: {r['isbn13']}")
            print(f"    Year: {r['published_year']}, Rating: {r['average_rating']} ({r['ratings_count']} votes)")
            print(f"    Categories: {r['categories']}")
            print(f"    Desc: {r['description'][:200]}...\n")

    asyncio.run(main())
