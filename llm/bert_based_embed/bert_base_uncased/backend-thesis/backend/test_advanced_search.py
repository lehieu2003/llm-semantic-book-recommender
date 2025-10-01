#!/usr/bin/env python3
"""
Test script for the advanced search functionality.
"""

import asyncio
import sys
import os

# Add the app directory to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

from app.services.book_service import BookService
from app.schemas.book import AdvancedSearchParams

async def test_advanced_search():
    """Test the advanced search functionality with various parameters."""
    
    book_service = BookService()
    
    print("🧪 Testing Advanced Search Functionality")
    print("=" * 50)
    
    # Test 1: Basic search with keyword
    print("\n1️⃣ Testing keyword search...")
    search_params = AdvancedSearchParams(
        keyword="python",
        limit=5
    )
    result = await book_service.advanced_search_books(search_params)
    print(f"   Result: {result['success']}")
    if result['success']:
        print(f"   Found {result['total']} books with 'python' in title")
        print(f"   Showing {len(result['books'])} books")
    else:
        print(f"   Error: {result['error']}")
    
    # Test 2: Author search
    print("\n2️⃣ Testing author search...")
    search_params = AdvancedSearchParams(
        author="stephen",
        limit=5
    )
    result = await book_service.advanced_search_books(search_params)
    print(f"   Result: {result['success']}")
    if result['success']:
        print(f"   Found {result['total']} books by authors containing 'stephen'")
        print(f"   Showing {len(result['books'])} books")
    else:
        print(f"   Error: {result['error']}")
    
    # Test 3: Category filter
    print("\n3️⃣ Testing category filter...")
    search_params = AdvancedSearchParams(
        category="fiction",
        limit=5
    )
    result = await book_service.advanced_search_books(search_params)
    print(f"   Result: {result['success']}")
    if result['success']:
        print(f"   Found {result['total']} fiction books")
        print(f"   Showing {len(result['books'])} books")
    else:
        print(f"   Error: {result['error']}")
    
    # Test 4: Year range filter
    print("\n4️⃣ Testing year range filter...")
    search_params = AdvancedSearchParams(
        published_year_from=2020,
        published_year_to=2023,
        limit=5
    )
    result = await book_service.advanced_search_books(search_params)
    print(f"   Result: {result['success']}")
    if result['success']:
        print(f"   Found {result['total']} books published between 2020-2023")
        print(f"   Showing {len(result['books'])} books")
    else:
        print(f"   Error: {result['error']}")
    
    # Test 5: Rating range filter
    print("\n5️⃣ Testing rating range filter...")
    search_params = AdvancedSearchParams(
        rating_from=4.0,
        rating_to=5.0,
        limit=5
    )
    result = await book_service.advanced_search_books(search_params)
    print(f"   Result: {result['success']}")
    if result['success']:
        print(f"   Found {result['total']} books with rating 4.0-5.0")
        print(f"   Showing {len(result['books'])} books")
    else:
        print(f"   Error: {result['error']}")
    
    # Test 6: Combined filters with sorting
    print("\n6️⃣ Testing combined filters with sorting...")
    search_params = AdvancedSearchParams(
        keyword="the",
        rating_from=3.5,
        order_by="rating",
        order_direction="desc",
        limit=3
    )
    result = await book_service.advanced_search_books(search_params)
    print(f"   Result: {result['success']}")
    if result['success']:
        print(f"   Found {result['total']} books with 'the' in title and rating >= 3.5")
        print(f"   Showing {len(result['books'])} books sorted by rating (desc)")
        for book in result['books']:
            print(f"     - {book['title']} (Rating: {book['average_rating']})")
    else:
        print(f"   Error: {result['error']}")
    
    # Test 7: Empty search (should return all books)
    print("\n7️⃣ Testing empty search (all books)...")
    search_params = AdvancedSearchParams(
        limit=5
    )
    result = await book_service.advanced_search_books(search_params)
    print(f"   Result: {result['success']}")
    if result['success']:
        print(f"   Found {result['total']} total books in database")
        print(f"   Showing {len(result['books'])} books")
    else:
        print(f"   Error: {result['error']}")
    
    print("\n✅ Advanced search testing completed!")

if __name__ == "__main__":
    asyncio.run(test_advanced_search())
