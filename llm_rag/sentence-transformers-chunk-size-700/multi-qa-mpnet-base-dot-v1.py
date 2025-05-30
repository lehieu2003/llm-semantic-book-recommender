import pandas as pd
import numpy as np
from dotenv import load_dotenv
import os
import pickle
import joblib
from pathlib import Path
import requests
import json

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
DB_CACHE = CACHE_DIR / "chroma_db_700_multi_qa_mpnet_base_dot_v1"
MODEL_CACHE = CACHE_DIR / "llm_model.pkl"

# Global variables for lazy loading
text_generator = None
db_books = None
books = None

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
                embedding_function=HuggingFaceEmbeddings(model_name="sentence-transformers/multi-qa-mpnet-base-dot-v1")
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
    """Detect user intent from message"""
    message_lower = message.lower()
    
    # Debug: Print intent detection
    print(f"🔍 DEBUG - Detecting intent for: {message}")
    
    # NEW: Specific book search detection - looking for specific titles/authors
    specific_book_keywords = ["find", "search for", "looking for", "where is", "do you have"]
    book_title_patterns = [
        "book called", "book titled", "novel called", "story called",
        "book by", "novel by", "written by", "author",
        "have you heard of", "know about", "familiar with"
    ]
    
    # Check if asking about a specific book/author
    has_specific_request = any(keyword in message_lower for keyword in specific_book_keywords)
    has_title_pattern = any(pattern in message_lower for pattern in book_title_patterns)
    
    # Look for quoted titles or capitalized words (likely book titles)
    has_quotes = '"' in message or "'" in message
    has_capitalized_words = any(word[0].isupper() for word in message.split()[1:] if len(word) > 3)
    
    # NEW: Book search intent - specific book/author queries
    if (has_specific_request or has_title_pattern or has_quotes or 
        (has_capitalized_words and any(word in message_lower for word in ["book", "novel", "author", "series"]))):
        print(f"🔍 DEBUG - Intent: book_search (specific book/author query)")
        return "book_search"
    
    # More precise book recommendation detection
    direct_rec_keywords = ["recommend", "suggest", "find me", "want to read", "need a book"]
    book_with_action = any(keyword in message_lower for keyword in direct_rec_keywords)
    
    # Genre-specific requests
    genre_keywords = ["romance", "romantic", "fantasy", "mystery", "thriller", "horror", 
                     "sci-fi", "science fiction", "comedy", "funny", "drama", "adventure",
                     "historical", "biography", "non-fiction", "fiction", "classic"]
    has_genre = any(genre in message_lower for genre in genre_keywords)
    
    # Mood/desire keywords that suggest wanting recommendations
    want_keywords = ["want something", "looking for something", "need something", "i want", "i need"]
    has_want = any(want in message_lower for want in want_keywords)
    
    # Book recommendation - more precise detection
    if book_with_action:
        print(f"🔍 DEBUG - Intent: book_recommendation (direct request)")
        return "book_recommendation"
    elif has_want and has_genre:
        print(f"🔍 DEBUG - Intent: book_recommendation (want + genre)")
        return "book_recommendation"
    elif has_genre and len(message.split()) <= 4 and any(word in message_lower for word in ["book", "novel", "story"]):
        print(f"🔍 DEBUG - Intent: book_recommendation (short genre request)")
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

def chat_with_bot(message: str, history: list) -> tuple:
    """Main chat function with conversational flow"""
    global conversation_history, user_preferences
    
    print(f"\n🔍 DEBUG - Processing message: {message}")
    
    # Detect user intent
    intent = detect_intent(message)
    print(f"🔍 DEBUG - Detected intent: {intent}")
    
    # Update preferences
    update_user_preferences(message, intent)
    
    # Generate response based on intent
    if intent == "greeting":
        bot_response = "Hello! I'm your AI book recommender. I'm here to help you discover amazing books tailored to your taste. What kind of story are you in the mood for today? 📚"
        books_to_show = []
        print(f"🔍 DEBUG - Greeting response generated")
    
    elif intent == "book_search":
        print(f"🔍 DEBUG - Processing specific book search")
        # Show loading message for first database use
        if db_books is None:
            bot_response = "🔍 Searching my book collection for the first time, please wait..."
            history.append([message, bot_response])
            # Load the database
            load_embeddings_db()
        
        # Search for specific books with fallback
        books_found, source = search_books_with_fallback(message, search_type="specific", limit=5)
        
        if books_found and source == "local":
            bot_response = f"Great! I found these books in my collection matching '{message}':\n\n"
            books_to_show = []
            
            for i, book in enumerate(books_found, 1):
                score_display = format_similarity_display(book['similarity_score']) if 'similarity_score' in book else ""
                
                bot_response += f"**{i}. {book['title']}** {score_display}\n"
                bot_response += f"by {book['authors']} • *{book['category']}*\n"
                bot_response += f"{book['description']}\n\n"
                books_to_show.append((book['thumbnail'], f"{book['title']} by {book['authors']}"))
            
            bot_response += "Is this what you were looking for? I can provide more details or suggest similar books! 📖"
            
        elif books_found and source == "web":
            bot_response = books_found[0]['description']
            books_to_show = []
            
        else:
            bot_response = f"I couldn't find '{message}' in my book collection or online. Could you check the spelling or try a different title? I can also recommend similar books if you tell me more about what you're looking for! 🤔"
            books_to_show = []
    
    elif intent == "book_recommendation":
        print(f"🔍 DEBUG - Processing book recommendation")
        # Show loading message for first database use
        if db_books is None:
            bot_response = "🔍 Loading book database for the first time, please wait..."
            history.append([message, bot_response])
            # Load the database
            load_embeddings_db()
            bot_response = "Database loaded! Let me find some books for you..."
        
        # Search for books using semantic search
        books_found, source = search_books_with_fallback(message, search_type="semantic", limit=6)
        
        if books_found and source == "local":
            # Calculate similarity statistics
            scores = [book['similarity_score'] for book in books_found if 'similarity_score' in book]
            avg_score = sum(scores) / len(scores) if scores else 0
            max_score = max(scores) if scores else 0
            
            bot_response = f"Perfect! I found some wonderful books for you based on '{message}'. "
            bot_response += f"Best match: {max_score:.1f}%, Average relevance: {avg_score:.1f}%\n\n"
            books_to_show = []
            
            for i, book in enumerate(books_found, 1):
                # Display similarity score
                score_display = format_similarity_display(book['similarity_score']) if 'similarity_score' in book else ""
                
                bot_response += f"**{i}. {book['title']}** {score_display}\n"
                bot_response += f"by {book['authors']} • *{book['category']}*\n"
                bot_response += f"{book['description']}\n\n"
                books_to_show.append((book['thumbnail'], f"{book['title']} by {book['authors']}"))
            
            bot_response += "Would you like more details about any of these books, or should I find something different? 🤔"
        else:
            bot_response = "I couldn't find specific books for that request, but I'd love to help! Could you tell me more about what you're looking for? For example, do you prefer fiction or non-fiction? Any favorite genres?"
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
        print(f"🔍 DEBUG - Processing farewell")
        bot_response = "Thank you for chatting with me! I hope you find some amazing books to read. Come back anytime for more recommendations! 📖✨"
        books_to_show = []
    
    else:  # general_chat
        print(f"🔍 DEBUG - Processing general_chat")
        # For general chat, use enhanced response system
        context = f"This is a book recommendation chatbot. User preferences: {user_preferences}. Keep responses book-related and helpful."
        print(f"🔍 DEBUG - Calling enhanced response system for general_chat")
        bot_response = generate_chatbot_response(message, context)
        books_to_show = []
    
    # Update conversation history
    conversation_history.append({"user": message, "bot": bot_response, "intent": intent})
    print(f"🔍 DEBUG - Final response: {bot_response[:100]}...")
    
    # Update Gradio history - replace loading message if present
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

# Create Gradio Interface
with gr.Blocks(theme=gr.themes.Soft(), title="AI Book Chat") as demo:
    gr.Markdown("""
    # 💬 AI Book Recommender Chat (chunk_size=700)
    ### Chat with me about books! I can recommend, discuss, and help you discover your next great read.
    
    ⚡ **Performance Note**: Models load automatically on first use. Subsequent interactions will be faster!
    🎯 **New Feature**: Enhanced search with local DB priority and similarity scores!
    🔍 **Smart Search**: Ask for specific books by title/author or get genre recommendations!
    """)
    
    with gr.Row():
        with gr.Column(scale=2):
            chatbot = gr.Chatbot(
                height=500,
                placeholder="Start chatting about books...",
                bubble_full_width=False
            )
            
            with gr.Row():
                msg = gr.Textbox(
                    placeholder="Type your message here... (e.g., 'I want a romantic fantasy book')",
                    container=False,
                    scale=4
                )
                submit_btn = gr.Button("Send 📤", variant="primary", scale=1)
                clear_btn = gr.Button("Reset Chat 🔄", variant="secondary", scale=1)
        
        with gr.Column(scale=1):
            gr.Markdown("### 📚 Recommended Books")
            book_gallery = gr.Gallery(
                label="Books for you",
                columns=1,
                rows=3,
                height=500
            )
    
    # Example prompts
    with gr.Row():
        gr.Markdown("### 💡 Try these prompts:")
        example_btn1 = gr.Button("I love fantasy books with dragons", size="sm")
        example_btn2 = gr.Button("Do you have Harry Potter?", size="sm") 
        example_btn3 = gr.Button("I want something romantic and funny", size="sm")
        example_btn4 = gr.Button("Book by Stephen King", size="sm")
    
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
    
    # Example button handlers
    example_btn1.click(lambda: "I love fantasy books with dragons", outputs=msg)
    example_btn2.click(lambda: "Do you have Harry Potter?", outputs=msg)
    example_btn3.click(lambda: "I want something romantic and funny", outputs=msg)
    example_btn4.click(lambda: "Book by Stephen King", outputs=msg)

if __name__ == "__main__":
    print("🚀 Starting AI Book Recommender with enhanced search...")
    print("💡 Tip: Ask for specific books by title/author or get personalized recommendations!")
    print("🎯 New: Smart search prioritizes local database with web fallback!")
    demo.launch(share=True, server_name="0.0.0.0")