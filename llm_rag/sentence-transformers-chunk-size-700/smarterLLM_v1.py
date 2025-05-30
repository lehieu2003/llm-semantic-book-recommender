import pandas as pd
import numpy as np
from dotenv import load_dotenv
import os
import pickle
import joblib
from pathlib import Path
import requests
import json
import re

from langchain_community.document_loaders import TextLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import CharacterTextSplitter
from langchain_chroma import Chroma

# Free LLM imports
from transformers import pipeline
import torch

import gradio as gr

load_dotenv()

# Cache directories
CACHE_DIR = Path("cache")
CACHE_DIR.mkdir(exist_ok=True)
BOOKS_CACHE = CACHE_DIR / "books_processed.pkl"
DB_CACHE = CACHE_DIR / "chroma_db_700_all_mpnet_base_v2_smarter"
MODEL_CACHE = CACHE_DIR / "llm_model.pkl"

# Global variables for lazy loading
text_generator = None
db_books = None
books = None

# Advanced configuration for intelligent responses
class QueryProcessor:
    """Advanced query processing and context understanding"""
    
    @staticmethod
    def extract_requirements(message: str) -> dict:
        """Extract detailed requirements from user message"""
        requirements = {
            "genres": [],
            "target_audience": None,
            "quantity": 5,  # default
            "response_format": "detailed",
            "exclusions": [],
            "specific_elements": [],
            "mood_keywords": [],
            "author_preferences": [],
            "book_characteristics": []
        }
        
        message_lower = message.lower()
        
        # Extract quantity
        quantity_patterns = [
            r"(\d+)\s+(?:books?|novels?|recommendations?)",
            r"(?:recommend|suggest|find)\s+(\d+)",
            r"give\s+me\s+(\d+)",
            r"(\d+)\s+(?:titles?|stories?)"
        ]
        
        for pattern in quantity_patterns:
            match = re.search(pattern, message_lower)
            if match:
                try:
                    requirements["quantity"] = min(int(match.group(1)), 10)  # Cap at 10
                    break
                except:
                    pass
        
        # Extract genres with advanced pattern matching
        genre_mapping = {
            "romantic": ["romance", "romantic"],
            "romance": ["romance", "romantic"],
            "fantasy": ["fantasy", "magical", "magic"],
            "sci-fi": ["science fiction", "sci-fi", "scifi", "space", "futuristic"],
            "science fiction": ["science fiction", "sci-fi", "scifi"],
            "mystery": ["mystery", "detective", "crime", "thriller"],
            "thriller": ["thriller", "suspense", "psychological"],
            "horror": ["horror", "scary", "dark", "supernatural"],
            "historical": ["historical", "period", "historical fiction"],
            "contemporary": ["contemporary", "modern", "current"],
            "literary": ["literary", "literary fiction"],
            "drama": ["drama", "dramatic"],
            "comedy": ["comedy", "funny", "humorous", "humor"],
            "adventure": ["adventure", "action"],
            "biography": ["biography", "biographical", "memoir"],
            "non-fiction": ["non-fiction", "nonfiction", "educational"]
        }
        
        for genre, keywords in genre_mapping.items():
            if any(keyword in message_lower for keyword in keywords):
                requirements["genres"].append(genre)
        
        # Extract target audience
        audience_patterns = {
            "adult": ["adult", "mature", "grown-up"],
            "young_adult": ["young adult", "ya", "teen", "teenage"],
            "children": ["children", "kids", "child"]
        }
        
        for audience, keywords in audience_patterns.items():
            if any(keyword in message_lower for keyword in keywords):
                requirements["target_audience"] = audience
                break
        
        # Extract exclusions
        exclusion_patterns = [
            r"avoid\s+([^.]+)",
            r"not\s+([^.]+)",
            r"don't\s+want\s+([^.]+)",
            r"exclude\s+([^.]+)"
        ]
        
        for pattern in exclusion_patterns:
            matches = re.findall(pattern, message_lower)
            for match in matches:
                requirements["exclusions"].extend(match.split())
        
        # Extract specific elements requested
        element_keywords = {
            "emotional_depth": ["deep emotional", "emotional connections", "emotional depth"],
            "complex_characters": ["complex characters", "well-developed", "character development"],
            "engaging_plot": ["engaging", "compelling", "captivating"],
            "love_stories": ["love stories", "romance", "relationships"],
            "descriptions": ["description", "summary", "details", "about"]
        }
        
        for element, keywords in element_keywords.items():
            if any(keyword in message_lower for keyword in keywords):
                requirements["specific_elements"].append(element)
        
        # Determine response format
        if any(word in message_lower for word in ["description", "summary", "details", "about"]):
            requirements["response_format"] = "with_descriptions"
        elif any(word in message_lower for word in ["list", "titles", "names"]):
            requirements["response_format"] = "list_only"
        else:
            requirements["response_format"] = "detailed"
        
        return requirements

    @staticmethod
    def build_search_query(requirements: dict, original_message: str) -> str:
        """Build optimized search query based on requirements"""
        query_parts = []
        
        # Add genres
        if requirements["genres"]:
            query_parts.extend(requirements["genres"])
        
        # Add specific elements
        element_mapping = {
            "emotional_depth": "emotional deep feelings",
            "complex_characters": "complex character development",
            "engaging_plot": "engaging story plot",
            "love_stories": "romance love relationship"
        }
        
        for element in requirements["specific_elements"]:
            if element in element_mapping:
                query_parts.append(element_mapping[element])
        
        # Add target audience context
        if requirements["target_audience"] == "adult":
            query_parts.append("mature adult fiction")
        elif requirements["target_audience"] == "young_adult":
            query_parts.append("young adult teen")
        
        # Fallback to original message if no specific parts
        if not query_parts:
            # Clean the original message
            clean_message = re.sub(r'\b(?:recommend|suggest|find|give|me|please|books?|novels?)\b', '', original_message.lower())
            query_parts.append(clean_message.strip())
        
        return " ".join(query_parts)

def load_books_data():
    """Load and cache books data"""
    global books
    
    if books is not None:
        return books
    
    print("Loading books data...")
    if BOOKS_CACHE.exists():
        print("Loading from cache...")
        books = pd.read_pickle(BOOKS_CACHE)
    else:
        print("Processing books data for first time...")
        books = pd.read_csv("books_with_emotions.csv")
        books["large_thumbnail"] = books["thumbnail"] + "&fife=w800"
        books["large_thumbnail"] = np.where(
            books["large_thumbnail"].isna(),
            "cover-not-found.jpg",
            books["large_thumbnail"],
        )
        # Cache the processed data
        books.to_pickle(BOOKS_CACHE)
        print("Books data cached!")
    
    return books

def load_embeddings_db():
    """Load and cache embeddings database"""
    global db_books
    
    if db_books is not None:
        return db_books
    
    print("Loading embeddings database...")
    if DB_CACHE.exists():
        print("Loading embeddings from cache...")
        try:
            db_books = Chroma(
                persist_directory=str(DB_CACHE),
                embedding_function=HuggingFaceEmbeddings(model_name="sentence-transformers/all-mpnet-base-v2")
            )
        except Exception as e:
            print(f"Error loading cached embeddings: {e}")
            print("Recreating embeddings database...")
            # Remove corrupted cache and recreate
            import shutil
            shutil.rmtree(DB_CACHE)
            return load_embeddings_db()
    else:
        print("Creating embeddings database for first time...")
        try:
            raw_documents = TextLoader("tagged_description.txt", encoding="utf-8").load()
            # Fix: Use proper chunk_size and split by lines (each line is a book)
            text_splitter = CharacterTextSplitter(
                separator="\n", 
                chunk_size=700,  # Changed from 0 to 700
                chunk_overlap=0,
                length_function=len
            )
            documents = text_splitter.split_documents(raw_documents)
            
            # Filter out empty documents
            documents = [doc for doc in documents if doc.page_content.strip()]
            
            if not documents:
                raise ValueError("No valid documents found after splitting")
            
            db_books = Chroma.from_documents(
                documents, 
                HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2"),
                persist_directory=str(DB_CACHE)
            )
            print("Embeddings database cached!")
        except Exception as e:
            print(f"Error creating embeddings database: {e}")
            # Fallback: create simple in-memory database with sample data
            from langchain.schema import Document
            sample_docs = [Document(page_content="Sample book description", metadata={})]
            db_books = Chroma.from_documents(
                sample_docs,
                HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
            )
            print("Created fallback embeddings database")
    
    return db_books

def load_llm_model():
    """Lazy load LLM model"""
    global text_generator
    
    if text_generator is not None:
        return text_generator
    
    print("Loading LLM model...")
    device = 0 if torch.cuda.is_available() else -1
    
    # Using a better model for text generation
    try:
        text_generator = pipeline(
            "text-generation",
            model="microsoft/DialoGPT-medium",
            device=device,
            max_new_tokens=100,
            truncation=True,
            pad_token_id=50256,
            eos_token_id=50256,
            do_sample=True,
            temperature=0.7
        )
    except Exception as e:
        print(f"Error loading DialoGPT: {e}")
        # Fallback to a simpler model
        text_generator = pipeline(
            "text-generation",
            model="gpt2",
            device=device,
            max_new_tokens=50,
            truncation=True,
            pad_token_id=50256
        )
    
    print("LLM model loaded!")
    return text_generator

# Initialize only essential data at startup
print("Initializing AI Book Recommender...")
books = load_books_data()
print("Ready! Models will load on first use.")

# Global conversation history
conversation_history = []
user_preferences = {
    "favorite_genres": [],
    "disliked_genres": [],
    "preferred_authors": [],
    "reading_mood": "any",
    "last_books_discussed": []
}

def detect_intent(message: str) -> str:
    """Enhanced intent detection with advanced pattern matching"""
    message_lower = message.lower()
    
    print(f"🔍 DEBUG - Detecting intent for: {message}")
    
    # Advanced recommendation detection
    recommendation_indicators = [
        r"recommend\s+(?:\d+\s+)?(?:books?|novels?)",
        r"suggest\s+(?:\d+\s+)?(?:books?|novels?)",
        r"(?:find|give)\s+me\s+(?:\d+\s+)?(?:books?|novels?)",
        r"looking\s+for\s+.*(?:books?|novels?|fiction)",
        r"want\s+(?:to\s+read\s+)?(?:\d+\s+)?(?:books?|novels?)",
        r"need\s+(?:\d+\s+)?(?:books?|novels?|recommendations?)"
    ]
    
    for pattern in recommendation_indicators:
        if re.search(pattern, message_lower):
            print(f"🔍 DEBUG - Intent: book_recommendation (advanced pattern match)")
            return "book_recommendation"
    
    # Enhanced specific book search
    specific_book_patterns = [
        r"do\s+you\s+have\s+[\"']?([^\"'?]+)[\"']?",
        r"(?:find|search)\s+(?:for\s+)?[\"']?([^\"'?]+)[\"']?",
        r"book\s+(?:called|titled|named)\s+[\"']?([^\"'?]+)[\"']?",
        r"(?:novel|story)\s+by\s+([^?]+)",
        r"heard\s+of\s+[\"']?([^\"'?]+)[\"']?"
    ]
    
    for pattern in specific_book_patterns:
        if re.search(pattern, message_lower):
            print(f"🔍 DEBUG - Intent: book_search (enhanced pattern)")
            return "book_search"
    
    # Genre-based recommendations
    genre_keywords = ["romance", "fantasy", "mystery", "thriller", "sci-fi", "horror", "historical", "contemporary"]
    has_genre = any(genre in message_lower for genre in genre_keywords)
    
    if has_genre and any(word in message_lower for word in ["books", "novels", "fiction", "stories"]):
        print(f"🔍 DEBUG - Intent: book_recommendation (genre-based)")
        return "book_recommendation"
    
    # Specific book information requests
    elif any(phrase in message_lower for phrase in ["tell me about", "what is", "describe", "summary", "about"]) and \
         any(word in message_lower for word in ["book", "novel", "story", "series"]):
        print(f"🔍 DEBUG - Intent: book_info")
        return "book_info"
    
    # Preference expressions
    elif any(word in message_lower for word in ["like", "love", "enjoy", "favorite"]) and \
         (has_genre or any(word in message_lower for word in ["book", "novel", "author", "reading"])):
        print(f"🔍 DEBUG - Intent: preference_positive")
        return "preference_positive"
    elif any(word in message_lower for word in ["dislike", "hate", "don't like", "not interested"]) and \
         (has_genre or any(word in message_lower for word in ["book", "novel", "author", "reading"])):
        print(f"🔍 DEBUG - Intent: preference_negative")
        return "preference_negative"
    
    # Greetings
    elif any(word in message_lower for word in ["hello", "hi", "hey", "start", "greetings"]):
        print(f"🔍 DEBUG - Intent: greeting")
        return "greeting"
    
    # Farewells
    elif any(word in message_lower for word in ["thanks", "thank you", "bye", "goodbye"]):
        print(f"🔍 DEBUG - Intent: farewell")
        return "farewell"
    
    # Everything else is general chat
    else:
        print(f"🔍 DEBUG - Intent: general_chat")
        return "general_chat"

def search_google_books(query: str, max_results: int = 3) -> str:
    """Search Google for book information when not found in local dataset"""
    try:
        # Google Books API (free, no key required for basic search)
        url = "https://www.googleapis.com/books/v1/volumes"
        params = {
            'q': query,
            'maxResults': max_results,
            'printType': 'books',
            'langRestrict': 'en'
        }
        
        print(f"🔍 DEBUG - Searching Google Books for: {query}")
        response = requests.get(url, params=params, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            
            if 'items' in data and len(data['items']) > 0:
                results = []
                for item in data['items'][:max_results]:
                    volume_info = item.get('volumeInfo', {})
                    title = volume_info.get('title', 'Unknown Title')
                    authors = ', '.join(volume_info.get('authors', ['Unknown Author']))
                    description = volume_info.get('description', 'No description available')
                    
                    results.append(f"**{title}** by {authors}\n{description}")
                
                # Add clear disclaimer about external search
                disclaimer = "📍 **Note**: This book is not in my local database. The information below is from web search:\n\n"
                return disclaimer + "\n\n".join(results) + "\n\n💡 For personalized recommendations from my curated book collection, try asking for genre-specific suggestions!"
            else:
                return None
        else:
            print(f"🔍 DEBUG - Google Books API error: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"🔍 DEBUG - Error searching Google Books: {e}")
        return None

def search_general_web(query: str) -> str:
    """Search web for general information (fallback)"""
    try:
        # Using a simple DuckDuckGo instant answer API (free, no key required)
        url = f"https://api.duckduckgo.com/"
        params = {
            'q': query,
            'format': 'json',
            'no_redirect': '1',
            'no_html': '1',
            'skip_disambig': '1'
        }
        
        print(f"🔍 DEBUG - Searching web for: {query}")
        response = requests.get(url, params=params, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            
            # Check for instant answer
            if data.get('AbstractText'):
                abstract = data['AbstractText']
                if len(abstract) > 300:
                    abstract = abstract[:300] + "..."
                return f"🌐 **Web Search Result**: {abstract}\n\n💡 This information is from general web search, not my book database."
            
            # Check for definition
            elif data.get('Definition'):
                definition = data['Definition']
                if len(definition) > 300:
                    definition = definition[:300] + "..."
                return f"🌐 **Web Search Definition**: {definition}\n\n💡 This information is from general web search, not my book database."
        
        return None
        
    except Exception as e:
        print(f"🔍 DEBUG - Error searching web: {e}")
        return None

def generate_chatbot_response(message: str, context: str = "") -> str:
    """Generate contextual chatbot response with web search fallback"""
    try:
        print(f"🔍 DEBUG - Generated Context: {context}")
        print(f"🔍 DEBUG - User Message: {message}")
        
        message_lower = message.lower()
        
        # Check if it's a book-related query first
        book_related_keywords = ['book', 'novel', 'author', 'story', 'read', 'literature', 'series', 'fiction']
        is_book_related = any(keyword in message_lower for keyword in book_related_keywords)
        
        # If asking about specific books, try Google Books first
        if is_book_related and any(word in message_lower for word in ['about', 'tell me', 'what is', 'who wrote']):
            # Extract potential book/author name
            google_result = search_google_books(message)
            if google_result:
                return google_result
        
        # Try LLM for book-related queries
        if is_book_related:
            try:
                generator = load_llm_model()
                prompt = f"As a helpful book recommender, respond to: {message}"
                print(f"🔍 DEBUG - Final Prompt: {prompt}")
                
                response = generator(
                    prompt,
                    max_new_tokens=80,
                    num_return_sequences=1,
                    temperature=0.7,
                    do_sample=True,
                    pad_token_id=50256,
                    eos_token_id=50256
                )
                
                generated = response[0]['generated_text'].replace(prompt, "").strip()
                
                if generated and len(generated) > 20:
                    # Clean up the response
                    sentences = generated.split('.')
                    if len(sentences) > 1:
                        bot_response = sentences[0] + '.'
                    else:
                        bot_response = generated
                    
                    if any(word in bot_response.lower() for word in ['book', 'read', 'story', 'author', 'recommend']):
                        print(f"🔍 DEBUG - Generated Response: {bot_response}")
                        # Add disclaimer for AI-generated responses about specific books
                        if any(word in message_lower for word in ['about', 'tell me', 'what is']):
                            bot_response += "\n\n📍 **Note**: This response is AI-generated. For verified book recommendations from my curated database, try asking for genre suggestions!"
                        return bot_response
            except Exception as e:
                print(f"🔍 DEBUG - LLM error: {e}")
        
        # For non-book queries or when LLM fails, try web search
        web_result = search_general_web(message)
        if web_result:
            return web_result + "\n\nBut I'm primarily here to help with book recommendations from my curated collection! What kind of books are you interested in?"
        
        # Final fallback responses
        if is_book_related:
            return "I'd love to help you with that book-related question! However, I couldn't find specific information in my database or online. Could you be more specific? I can recommend books from my curated collection by genre, mood, or themes."
        else:
            return "That's an interesting question! While I'm primarily designed to help with book recommendations from my curated collection, I'm here to chat. What kind of books do you enjoy reading?"
        
    except Exception as e:
        print(f"🔍 DEBUG - Error in response generation: {e}")
        return "I'd be happy to help you explore books from my curated collection! What are you interested in reading?"

def format_similarity_display(score: float) -> str:
    """Format similarity score for user display"""
    if score >= 90:
        return f"🔥 {score:.1f}% match (Excellent)"
    elif score >= 80:
        return f"⭐ {score:.1f}% match (Very Good)"
    elif score >= 70:
        return f"✅ {score:.1f}% match (Good)"
    elif score >= 60:
        return f"👍 {score:.1f}% match (Fair)"
    else:
        return f"📖 {score:.1f}% match"

def search_books_conversational(query: str, limit: int = 5) -> list:
    """Search books and return formatted results with similarity scores"""
    try:
        # Lazy load the database
        db = load_embeddings_db()
        books_data = load_books_data()
        
        # Enhanced query for better search
        enhanced_query = f"books about {query}"
        
        # Use similarity_search_with_score to get scores
        recs_with_scores = db.similarity_search_with_score(enhanced_query, k=20)
        
        # Extract ISBN and scores
        books_with_scores = []
        for doc, score in recs_with_scores:
            try:
                isbn = int(doc.page_content.strip('"').split()[0])
                books_with_scores.append((isbn, score))
            except:
                continue
        
        # Filter books and keep scores
        results = []
        for isbn, distance_score in books_with_scores[:limit]:
            book_data = books_data[books_data["isbn13"] == isbn]
            if not book_data.empty:
                row = book_data.iloc[0]
                
                # Format authors
                authors_split = row["authors"].split(";")
                if len(authors_split) == 2:
                    authors_str = f"{authors_split[0]} and {authors_split[1]}"
                elif len(authors_split) > 2:
                    authors_str = f"{', '.join(authors_split[:-1])}, and {authors_split[-1]}"
                else:
                    authors_str = row["authors"]
                
                # Fix: Convert distance to similarity percentage correctly
                # Chroma returns cosine distance (0-2), where 0 = identical, 2 = completely different
                # Convert to similarity: (2 - distance) / 2 * 100
                similarity_percentage = max(0, min(100, (2 - distance_score) / 2 * 100))
                
                book_info = {
                    "title": row["title"],
                    "authors": authors_str,
                    "description": row["description"],
                    "category": row["simple_categories"],
                    "thumbnail": row["large_thumbnail"],
                    "similarity_score": similarity_percentage  # Now correctly calculated
                }
                results.append(book_info)
        
        return results
    except:
        return []

def update_user_preferences(message: str, intent: str):
    """Update user preferences based on conversation"""
    global user_preferences
    
    print(f"🔍 DEBUG - Updating preferences for intent: {intent}")
    print(f"🔍 DEBUG - Current preferences: {user_preferences}")
    
    if intent == "preference_positive":
        # Extract genres/authors mentioned
        message_lower = message.lower()
        genres = ["fiction", "romance", "mystery", "fantasy", "science fiction", "horror", "thriller"]
        for genre in genres:
            if genre in message_lower and genre not in user_preferences["favorite_genres"]:
                user_preferences["favorite_genres"].append(genre)
                print(f"🔍 DEBUG - Added {genre} to favorite_genres")
    
    elif intent == "preference_negative":
        message_lower = message.lower()
        genres = ["fiction", "romance", "mystery", "fantasy", "science fiction", "horror", "thriller"]
        for genre in genres:
            if genre in message_lower and genre not in user_preferences["disliked_genres"]:
                user_preferences["disliked_genres"].append(genre)
                print(f"🔍 DEBUG - Added {genre} to disliked_genres")
    
    print(f"🔍 DEBUG - Updated preferences: {user_preferences}")

def smart_filter_books(books_found: list, requirements: dict) -> list:
    """Intelligently filter books based on extracted requirements"""
    if not books_found:
        return books_found
    
    filtered_books = books_found.copy()
    
    # Filter by target audience
    if requirements["target_audience"] == "adult":
        # Prefer books not in YA categories
        ya_keywords = ["young adult", "teen", "teenage", "ya", "children"]
        filtered_books = [
            book for book in filtered_books 
            if not any(keyword in book.get("category", "").lower() for keyword in ya_keywords)
        ]
        # If we filtered out too many, keep the best matches
        if len(filtered_books) < requirements["quantity"] // 2:
            filtered_books = books_found
    
    # Apply exclusions
    if requirements["exclusions"]:
        exclusion_terms = [term.strip() for term in requirements["exclusions"] if len(term.strip()) > 2]
        for term in exclusion_terms:
            filtered_books = [
                book for book in filtered_books
                if term not in book.get("category", "").lower() and 
                   term not in book.get("description", "").lower()
            ]
    
    # Sort by similarity score if available
    if filtered_books and "similarity_score" in filtered_books[0]:
        filtered_books.sort(key=lambda x: x.get("similarity_score", 0), reverse=True)
    
    return filtered_books[:requirements["quantity"]]

def generate_intelligent_response(books_found: list, requirements: dict, query: str) -> str:
    """Generate contextually appropriate response based on requirements"""
    if not books_found:
        return generate_no_results_response(requirements, query)
    
    # Calculate match quality
    scores = [book.get('similarity_score', 0) for book in books_found]
    avg_score = sum(scores) / len(scores) if scores else 0
    
    # Build response header
    response_parts = []
    
    # Contextual greeting
    if requirements["target_audience"]:
        audience_text = "adult" if requirements["target_audience"] == "adult" else requirements["target_audience"]
        response_parts.append(f"Perfect! Here are {len(books_found)} excellent {audience_text} ")
    else:
        response_parts.append(f"Great! I found {len(books_found)} wonderful ")
    
    # Add genre context
    if requirements["genres"]:
        genre_text = " & ".join(requirements["genres"])
        response_parts.append(f"{genre_text} ")
    
    response_parts.append(f"book{'s' if len(books_found) > 1 else ''} for you")
    
    # Add specific elements mentioned
    if requirements["specific_elements"]:
        element_descriptions = {
            "emotional_depth": "with deep emotional connections",
            "complex_characters": "featuring complex, well-developed characters",
            "engaging_plot": "with engaging and compelling plots",
            "love_stories": "with captivating love stories"
        }
        
        mentioned_elements = [
            element_descriptions.get(element, element) 
            for element in requirements["specific_elements"] 
            if element in element_descriptions
        ]
        
        if mentioned_elements:
            response_parts.append(f" {', '.join(mentioned_elements)}")
    
    # Add quality indicator
    if avg_score >= 80:
        response_parts.append(f" (Match quality: {avg_score:.1f}% - Excellent!)")
    elif avg_score >= 70:
        response_parts.append(f" (Match quality: {avg_score:.1f}% - Very Good)")
    
    response_parts.append(":\n\n")
    
    # Format book list based on requested format
    if requirements["response_format"] == "list_only":
        for i, book in enumerate(books_found, 1):
            response_parts.append(f"{i}. **{book['title']}** by {book['authors']}\n")
    
    elif requirements["response_format"] == "with_descriptions":
        for i, book in enumerate(books_found, 1):
            score_display = format_similarity_display(book.get('similarity_score', 0))
            response_parts.append(f"**{i}. {book['title']}** {score_display}\n")
            response_parts.append(f"*by {book['authors']} • {book['category']}*\n\n")
            
            # Provide short description as requested
            description = book.get('description', '')
            if len(description) > 200:
                description = description[:200] + "..."
            response_parts.append(f"{description}\n\n")
    
    else:  # detailed format
        for i, book in enumerate(books_found, 1):
            score_display = format_similarity_display(book.get('similarity_score', 0))
            response_parts.append(f"**{i}. {book['title']}** {score_display}\n")
            response_parts.append(f"by {book['authors']} • *{book['category']}*\n")
            response_parts.append(f"{book['description']}\n\n")
    
    # Add contextual closing
    closing_suggestions = []
    
    if requirements["response_format"] == "with_descriptions":
        closing_suggestions.append("Would you like more detailed information about any of these books?")
    
    if requirements["target_audience"] == "adult":
        closing_suggestions.append("All of these are perfect for mature readers.")
    
    if requirements["specific_elements"]:
        closing_suggestions.append("Each of these books delivers on the specific elements you're looking for.")
    
    if closing_suggestions:
        response_parts.append(" ".join(closing_suggestions))
    else:
        response_parts.append("Would you like more details about any of these, or shall I find something different? 📚")
    
    return "".join(response_parts)

def generate_no_results_response(requirements: dict, query: str) -> str:
    """Generate helpful response when no books are found"""
    response_parts = ["I understand you're looking for "]
    
    if requirements["target_audience"]:
        response_parts.append(f"{requirements['target_audience']} ")
    
    if requirements["genres"]:
        response_parts.append(f"{' & '.join(requirements['genres'])} ")
    
    response_parts.append("books")
    
    if requirements["specific_elements"]:
        elements = requirements["specific_elements"]
        if "emotional_depth" in elements:
            response_parts.append(" with deep emotional connections")
        if "complex_characters" in elements:
            response_parts.append(" and complex characters")
    
    response_parts.append(". ")
    
    # Provide helpful alternatives
    response_parts.append("Let me try a broader search or suggest some alternatives. ")
    response_parts.append("Could you tell me more about what you're in the mood for? ")
    response_parts.append("For example, any specific themes, time periods, or authors you enjoy?")
    
    return "".join(response_parts)

def chat_with_bot(message: str, history: list) -> tuple:
    """Enhanced main chat function with intelligent processing"""
    global conversation_history, user_preferences
    
    print(f"\n🔍 DEBUG - Processing message: {message}")
    
    # Process the query to extract detailed requirements
    requirements = QueryProcessor.extract_requirements(message)
    print(f"🔍 DEBUG - Extracted requirements: {requirements}")
    
    # Detect intent with enhanced detection
    intent = detect_intent(message)
    print(f"🔍 DEBUG - Detected intent: {intent}")
    
    # Update preferences
    update_user_preferences(message, intent)
    
    # Generate response based on intent
    if intent == "greeting":
        bot_response = "Hello! I'm your AI book recommender. I can understand detailed requests and provide personalized recommendations. For example, you could ask: 'I'm looking for 3 romantic fantasy novels for adults with complex characters' - I'll understand exactly what you need! 📚✨"
        books_to_show = []
    
    elif intent == "book_search":
        print(f"🔍 DEBUG - Processing specific book search")
        if db_books is None:
            bot_response = "🔍 Searching my book collection for the first time, please wait..."
            history.append([message, bot_response])
            load_embeddings_db()
        
        books_found, source = search_books_with_fallback(message, search_type="specific", limit=requirements["quantity"])
        
        if books_found and source == "local":
            # Apply intelligent filtering
            filtered_books = smart_filter_books(books_found, requirements)
            bot_response = generate_intelligent_response(filtered_books, requirements, message)
            books_to_show = [(book['thumbnail'], f"{book['title']} by {book['authors']}") for book in filtered_books]
        elif books_found and source == "web":
            bot_response = books_found[0]['description']
            books_to_show = []
        else:
            bot_response = generate_no_results_response(requirements, message)
            books_to_show = []
    
    elif intent == "book_recommendation":
        print(f"🔍 DEBUG - Processing intelligent book recommendation")
        if db_books is None:
            bot_response = "🔍 Loading book database for the first time, please wait..."
            history.append([message, bot_response])
            load_embeddings_db()
            bot_response = "Database loaded! Let me find the perfect books for you..."
        
        # Build optimized search query
        search_query = QueryProcessor.build_search_query(requirements, message)
        print(f"🔍 DEBUG - Optimized search query: {search_query}")
        
        # Search with enhanced query
        books_found, source = search_books_with_fallback(search_query, search_type="semantic", limit=requirements["quantity"] * 2)
        
        if books_found and source == "local":
            # Apply intelligent filtering
            filtered_books = smart_filter_books(books_found, requirements)
            bot_response = generate_intelligent_response(filtered_books, requirements, message)
            books_to_show = [(book['thumbnail'], f"{book['title']} by {book['authors']}") for book in filtered_books]
        else:
            bot_response = generate_no_results_response(requirements, message)
            books_to_show = []
    
    elif intent == "book_info":
        print(f"🔍 DEBUG - Processing book_info intent")
        # Show loading message for first LLM use
        if text_generator is None:
            bot_response = "🤖 Loading AI model for the first time, please wait..."
            history.append([message, bot_response])
            # Load the model
            load_llm_model()
        
        # Generate detailed info using enhanced response system
        context = f"User is asking about book information. Previous preferences: {user_preferences}"
        print(f"🔍 DEBUG - Calling enhanced response system for book_info")
        bot_response = generate_chatbot_response(message, context)
        books_to_show = []
    
    elif intent == "preference_positive" or intent == "preference_negative":
        print(f"🔍 DEBUG - Processing preference intent: {intent}")
        bot_response = f"Thanks for letting me know! I'll keep that in mind for future recommendations. "
        if user_preferences["favorite_genres"]:
            bot_response += f"So far I know you like: {', '.join(user_preferences['favorite_genres'])}. "
        bot_response += "What would you like to read next?"
        books_to_show = []
    
    elif intent == "farewell":
        bot_response = "Thank you for using the AI Book Recommender! I hope you found exactly what you were looking for. Come back anytime for more personalized recommendations! 📖✨"
        books_to_show = []
    
    else:  # general_chat and others
        context = f"This is an intelligent book recommendation system. User preferences: {user_preferences}. Requirements: {requirements}"
        bot_response = generate_chatbot_response(message, context)
        books_to_show = []
    
    # Update conversation history with requirements
    conversation_history.append({
        "user": message, 
        "bot": bot_response, 
        "intent": intent,
        "requirements": requirements
    })
    
    # Update Gradio history
    if history and ("Loading" in history[-1][1] or "please wait" in history[-1][1]):
        history[-1] = [message, bot_response]
    else:
        history.append([message, bot_response])
    
    return history, books_to_show

def reset_conversation():
    """Reset conversation and preferences"""
    global conversation_history, user_preferences
    conversation_history = []
    user_preferences = {
        "favorite_genres": [],
        "disliked_genres": [],
        "preferred_authors": [],
        "reading_mood": "any",
        "last_books_discussed": []
    }
    return [], []

def search_local_books_by_title_author(query: str, limit: int = 5) -> list:
    """Search for specific books in local database by title or author"""
    try:
        books_data = load_books_data()
        query_lower = query.lower()
        
        print(f"🔍 DEBUG - Searching local DB for: {query}")
        
        # Clean query - remove common words
        clean_query = query_lower.replace("book called", "").replace("novel called", "").replace("by", "").strip()
        
        results = []
        
        # Search by exact title match first
        title_matches = books_data[books_data["title"].str.lower().str.contains(clean_query, na=False, regex=False)]
        
        # Search by author match
        author_matches = books_data[books_data["authors"].str.lower().str.contains(clean_query, na=False, regex=False)]
        
        # Combine results, prioritize title matches
        all_matches = pd.concat([title_matches, author_matches]).drop_duplicates(subset=['isbn13'])
        
        print(f"🔍 DEBUG - Found {len(all_matches)} local matches")
        
        for _, row in all_matches.head(limit).iterrows():
            # Format authors
            authors_split = row["authors"].split(";")
            if len(authors_split) == 2:
                authors_str = f"{authors_split[0]} and {authors_split[1]}"
            elif len(authors_split) > 2:
                authors_str = f"{', '.join(authors_split[:-1])}, and {authors_split[-1]}"
            else:
                authors_str = row["authors"]
            
            book_info = {
                "title": row["title"],
                "authors": authors_str,
                "description": row["description"],
                "category": row["simple_categories"],
                "thumbnail": row["large_thumbnail"],
                "source": "local",
                "similarity_score": 95.0  # High score for exact matches
            }
            results.append(book_info)
        
        return results
        
    except Exception as e:
        print(f"🔍 DEBUG - Error searching local DB: {e}")
        return []

def search_books_with_fallback(query: str, search_type: str = "semantic", limit: int = 5) -> tuple:
    """
    Unified search function with local DB priority and web fallback
    Returns (results, source) where source is 'local' or 'web'
    """
    print(f"🔍 DEBUG - Unified search for: {query}, type: {search_type}")
    
    # Step 1: Always try local database first
    if search_type == "specific":
        # For specific book searches, use title/author search
        local_results = search_local_books_by_title_author(query, limit)
    else:
        # For semantic searches, use embedding search
        local_results = search_books_conversational(query, limit)
    
    if local_results:
        print(f"🔍 DEBUG - Found {len(local_results)} results in local DB")
        return local_results, "local"
    
    # Step 2: Only search web if nothing found locally
    print(f"🔍 DEBUG - No local results, trying web search")
    web_result = search_google_books(query, max_results=3)
    
    if web_result:
        # Convert web result to consistent format
        web_results = [{
            "title": "Web Search Results",
            "authors": "Various",
            "description": web_result,
            "category": "External Search",
            "thumbnail": "cover-not-found.jpg",
            "source": "web",
            "similarity_score": 50.0
        }]
        return web_results, "web"
    
    # Step 3: No results found anywhere
    return [], "none"

# Create enhanced Gradio Interface
with gr.Blocks(theme=gr.themes.Soft(), title="AI Book Chat") as demo:
    gr.Markdown("""
    # 🧠 Intelligent AI Book Recommender Chat
    ### Advanced conversational AI that understands your detailed requests!
    
    ✨ **Smart Features**: 
    - Understands complex requests with multiple criteria
    - Extracts target audience, genres, quantity, and specific requirements
    - Provides contextually appropriate responses
    - Filters results based on your preferences
    
    🎯 **Example Requests**:
    - "I'm looking for 3 romantic fantasy novels for adults with complex characters"
    - "Recommend 5 mystery books with psychological depth, avoid young adult"
    - "Find me contemporary fiction about relationships, give short descriptions"
    """)
    
    with gr.Row():
        with gr.Column(scale=2):
            chatbot = gr.Chatbot(
                height=500,
                placeholder="Ask me for book recommendations with detailed requirements...",
                bubble_full_width=False
            )
            
            with gr.Row():
                msg = gr.Textbox(
                    placeholder="Try: 'I need 4 adult romance novels with emotional depth and complex characters'",
                    container=False,
                    scale=4
                )
                submit_btn = gr.Button("Send 📤", variant="primary", scale=1)
                clear_btn = gr.Button("Reset Chat 🔄", variant="secondary", scale=1)
        
        with gr.Column(scale=1):
            gr.Markdown("### 📚 Smart Recommendations")
            book_gallery = gr.Gallery(
                label="Personalized for you",
                columns=1,
                rows=3,
                height=500
            )
    
    # Enhanced example prompts
    with gr.Row():
        gr.Markdown("### 💡 Try these intelligent prompts:")
        example_btn1 = gr.Button("5 adult romantic fantasy books with emotional depth", size="sm")
        example_btn2 = gr.Button("Mystery novels for mature readers, avoid gore", size="sm") 
        example_btn3 = gr.Button("3 contemporary fiction books, give descriptions", size="sm")
        example_btn4 = gr.Button("Historical novels with strong female characters", size="sm")
    
    # Event handlers
    def handle_submit(message, history):
        if message.strip():
            return chat_with_bot(message, history) + ("",)
        return history, [], ""
    
    submit_btn.click(
        handle_submit,
        inputs=[msg, chatbot],
        outputs=[chatbot, book_gallery, msg]
    )
    
    msg.submit(
        handle_submit,
        inputs=[msg, chatbot], 
        outputs=[chatbot, book_gallery, msg]
    )
    
    clear_btn.click(
        reset_conversation,
        outputs=[chatbot, book_gallery]
    )
    
    # Enhanced example button handlers
    example_btn1.click(lambda: "I'm looking for 5 adult romantic fantasy books with emotional depth and complex characters", outputs=msg)
    example_btn2.click(lambda: "Recommend mystery novels for mature readers, avoid gore and violence", outputs=msg)
    example_btn3.click(lambda: "Find me 3 contemporary fiction books about relationships, give short descriptions", outputs=msg)
    example_btn4.click(lambda: "I want historical novels with strong female characters and engaging plots", outputs=msg)

if __name__ == "__main__":
    print("🚀 Starting Intelligent AI Book Recommender...")
    print("🧠 Enhanced with advanced query processing and contextual understanding!")
    print("💡 Try detailed requests like: 'I need 4 adult romance novels with emotional depth'")
    demo.launch(share=True, server_name="0.0.0.0")