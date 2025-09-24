import aiohttp
import asyncio
import logging
from typing import Dict, List, Optional, Any
import re
from datetime import datetime
import psycopg

from app.core.config import settings

logger = logging.getLogger(__name__)

class ExternalBookService:
    """Service for fetching books from external APIs when not found in local database."""
    
    def __init__(self):
        """Initialize external book service."""
        self.google_books_api_url = "https://www.googleapis.com/books/v1/volumes"
        self.openlibrary_api_url = "https://openlibrary.org/search.json"
    
    def get_db_conn(self):
        """Get database connection."""
        from app.core.database import get_db_connection
        return get_db_connection()
    
    async def search_google_books(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        """
        Search for books using Google Books API.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            
        Returns:
            Dict containing search results
        """
        try:
            params = {
                'q': query,
                'maxResults': max_results,
                'printType': 'books',
                'langRestrict': 'en',
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(self.google_books_api_url, params=params) as response:
                    if response.status != 200:
                        logger.error(f"Google Books API error: {response.status}")
                        return {"success": False, "error": f"API error: {response.status}"}
                    
                    data = await response.json()
                    
                    if 'items' not in data or not data['items']:
                        return {"success": False, "error": "No books found"}
                    
                    # Process and format books
                    books = []
                    for item in data['items']:
                        book = self._process_google_book(item)
                        if book:
                            books.append(book)
                    
                    return {
                        "success": True,
                        "source": "google_books",
                        "books": books[:max_results]
                    }
                    
        except Exception as e:
            logger.error(f"Error in Google Books API: {e}", exc_info=True)
            return {"success": False, "error": str(e)}
    
    def _process_google_book(self, item: Dict) -> Optional[Dict]:
        """Process a Google Books API item into our standard format."""
        try:
            volume_info = item.get('volumeInfo', {})
            
            # Extract ISBN-13 if available
            isbn13 = None
            isbn10 = None
            if 'industryIdentifiers' in volume_info:
                for identifier in volume_info['industryIdentifiers']:
                    if identifier.get('type') == 'ISBN_13':
                        isbn13 = identifier.get('identifier')
                    elif identifier.get('type') == 'ISBN_10':
                        isbn10 = identifier.get('identifier')
            
            # Clean ISBN (remove dashes)
            if isbn13:
                isbn13 = re.sub(r'[^0-9X]', '', isbn13)
            if isbn10:
                isbn10 = re.sub(r'[^0-9X]', '', isbn10)
            
            # Process categories
            categories = volume_info.get('categories', [])
            if not categories:
                categories = []
            
            # Process publication date
            published_date = volume_info.get('publishedDate')
            published_year = None
            
            if published_date:
                try:
                    # Extract year from date string
                    match = re.search(r'\d{4}', published_date)
                    if match:
                        published_year = int(match.group())
                except:
                    pass
            
            # Create standardized book object
            book = {
                "isbn13": isbn13 or f"GOOG{item.get('id', '')[-10:]}",  # Generate pseudo-ISBN if missing
                "isbn10": isbn10,
                "title": volume_info.get('title', 'Unknown Title'),
                "author": ', '.join(volume_info.get('authors', ['Unknown'])),
                "publisher": volume_info.get('publisher'),
                "publication_date": published_date,
                "publication_year": published_year,
                "categories": categories,
                "description": volume_info.get('description'),
                "page_count": volume_info.get('pageCount'),
                "rating": volume_info.get('averageRating'),
                "rating_count": volume_info.get('ratingsCount'),
                "language": volume_info.get('language'),
                "image_url": volume_info.get('imageLinks', {}).get('thumbnail'),
                "info_link": volume_info.get('infoLink'),
                "source": "google_books",
                "external_id": item.get('id')
            }
            
            return book
        except Exception as e:
            logger.error(f"Error processing Google book: {e}")
            return None
    
    async def search_openlibrary(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        """
        Search for books using Open Library API.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            
        Returns:
            Dict containing search results
        """
        try:
            params = {
                'q': query,
                'limit': max_results * 2,  # Request more to filter out books without ISBN
                'fields': 'key,title,author_name,isbn,cover_i,first_publish_year,publisher,subject'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(self.openlibrary_api_url, params=params) as response:
                    if response.status != 200:
                        logger.error(f"Open Library API error: {response.status}")
                        return {"success": False, "error": f"API error: {response.status}"}
                    
                    data = await response.json()
                    
                    if 'docs' not in data or not data['docs']:
                        return {"success": False, "error": "No books found"}
                    
                    # Process and format books
                    books = []
                    for doc in data['docs']:
                        book = self._process_openlibrary_book(doc)
                        if book:
                            books.append(book)
                    
                    return {
                        "success": True,
                        "source": "openlibrary",
                        "books": books[:max_results]
                    }
                    
        except Exception as e:
            logger.error(f"Error in Open Library API: {e}", exc_info=True)
            return {"success": False, "error": str(e)}
    
    def _process_openlibrary_book(self, doc: Dict) -> Optional[Dict]:
        """Process an Open Library API document into our standard format."""
        try:
            # Extract ISBN-13 if available
            isbn13 = None
            isbn10 = None
            
            if 'isbn' in doc and isinstance(doc['isbn'], list):
                for isbn in doc['isbn']:
                    if len(isbn) == 13:
                        isbn13 = isbn
                        break
                    elif len(isbn) == 10:
                        isbn10 = isbn
            
            # Clean ISBN (remove dashes)
            if isbn13:
                isbn13 = re.sub(r'[^0-9X]', '', isbn13)
            if isbn10:
                isbn10 = re.sub(r'[^0-9X]', '', isbn10)
            
            # Get cover image URL
            cover_url = None
            if 'cover_i' in doc:
                cover_id = doc['cover_i']
                cover_url = f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg"
            
            # Create standardized book object
            book = {
                "isbn13": isbn13 or f"OL{doc.get('key', '').replace('/works/', '')}",  # Generate pseudo-ISBN if missing
                "isbn10": isbn10,
                "title": doc.get('title', 'Unknown Title'),
                "author": ', '.join(doc.get('author_name', ['Unknown'])),
                "publisher": ', '.join(doc.get('publisher', [])) if 'publisher' in doc else None,
                "publication_year": doc.get('first_publish_year'),
                "categories": doc.get('subject', []),
                "description": None,  # OpenLibrary search doesn't return descriptions
                "page_count": None,
                "rating": None,
                "language": doc.get('language', [None])[0] if 'language' in doc else None,
                "image_url": cover_url,
                "info_link": f"https://openlibrary.org{doc.get('key')}" if 'key' in doc else None,
                "source": "openlibrary",
                "external_id": doc.get('key', '').replace('/works/', '')
            }
            
            return book
        except Exception as e:
            logger.error(f"Error processing Open Library book: {e}")
            return None
    
    async def search_external(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        """
        Search both Google Books and Open Library and combine results.
        
        Args:
            query: Search query string
            max_results: Maximum number of results per source
            
        Returns:
            Dict containing combined search results
        """
        try:
            # Run both searches in parallel
            google_task = asyncio.create_task(self.search_google_books(query, max_results))
            openlibrary_task = asyncio.create_task(self.search_openlibrary(query, max_results))
            
            google_results, openlibrary_results = await asyncio.gather(
                google_task, openlibrary_task
            )
            
            # Combine results
            all_books = []
            
            # Add Google Books results
            if google_results.get("success", False):
                all_books.extend(google_results.get("books", []))
            
            # Add Open Library results, avoiding duplicates by ISBN
            if openlibrary_results.get("success", False):
                existing_isbns = {book["isbn13"] for book in all_books}
                for book in openlibrary_results.get("books", []):
                    if book["isbn13"] not in existing_isbns:
                        all_books.append(book)
                        existing_isbns.add(book["isbn13"])
            
            # Sort by completeness of data
            all_books.sort(
                key=lambda b: (
                    b.get("image_url") is not None,  # Has cover image
                    b.get("description") is not None,  # Has description
                    b.get("rating") is not None,  # Has rating
                    len(b.get("categories", [])),  # Number of categories
                ),
                reverse=True
            )
            
            return {
                "success": len(all_books) > 0,
                "books": all_books[:max_results],
                "total": len(all_books)
            }
            
        except Exception as e:
            logger.error(f"Error in external book search: {e}", exc_info=True)
            return {"success": False, "error": str(e)}
    
    async def save_external_book_to_db(self, book_data: Dict) -> Dict[str, Any]:
        """
        Save an external book to our database.
        
        Args:
            book_data: Book data to save
            
        Returns:
            Dict with save status
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            try:
                with conn.cursor() as cur:
                    # Check if book already exists
                    cur.execute(
                        "SELECT isbn13 FROM books WHERE isbn13 = %s",
                        (book_data["isbn13"],)
                    )
                    
                    if cur.fetchone():
                        # Book already exists, update it
                        return {"success": True, "status": "exists", "isbn13": book_data["isbn13"]}
                    
                    # Insert new book
                    cur.execute("""
                        INSERT INTO books (
                            isbn13, isbn10, title, author, publisher, 
                            publication_year, categories, image_url, description, 
                            page_count, rating, rating_count, created_at, updated_at
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 
                            NOW(), NOW()
                        ) RETURNING isbn13
                    """, (
                        book_data["isbn13"],
                        book_data.get("isbn10"),
                        book_data["title"],
                        book_data["author"],
                        book_data.get("publisher"),
                        book_data.get("publication_year"),
                        book_data.get("categories", []),
                        book_data.get("image_url"),
                        book_data.get("description"),
                        book_data.get("page_count"),
                        book_data.get("rating"),
                        book_data.get("rating_count")
                    ))
                    
                    conn.commit()
                    
                    return {
                        "success": True,
                        "status": "created",
                        "isbn13": book_data["isbn13"]
                    }
            finally:
                conn.close()
                
        except Exception as e:
            logger.error(f"Error saving external book: {e}", exc_info=True)
            return {"success": False, "error": str(e)}


# Singleton instance
_external_book_service = None

def get_external_book_service() -> ExternalBookService:
    """Get singleton instance of ExternalBookService."""
    global _external_book_service
    if _external_book_service is None:
        _external_book_service = ExternalBookService()
    return _external_book_service