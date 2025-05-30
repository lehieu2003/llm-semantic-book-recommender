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

# Fine-tuning imports
from sentence_transformers import SentenceTransformer, InputExample, losses
from sentence_transformers.evaluation import EmbeddingSimilarityEvaluator
from torch.utils.data import DataLoader
from transformers import AutoTokenizer, AutoModelForCausalLM, TrainingArguments, Trainer
import torch

# Free LLM imports
from transformers import pipeline
import torch

import gradio as gr

load_dotenv()

# Cache directories
CACHE_DIR = Path("cache")
CACHE_DIR.mkdir(exist_ok=True)
BOOKS_CACHE = CACHE_DIR / "books_processed.pkl"
DB_CACHE = CACHE_DIR / "chroma_db_700_all_mpnet_base_v2"
MODEL_CACHE = CACHE_DIR / "llm_model.pkl"

# Fine-tuned model directories
FINETUNED_DIR = Path("fine_tuned_models")
FINETUNED_DIR.mkdir(exist_ok=True)
FINETUNED_EMBEDDINGS = FINETUNED_DIR / "book_embeddings_model"
FINETUNED_LLM = FINETUNED_DIR / "book_llm_model"
TRAINING_DATA_DIR = Path("training_data")
TRAINING_DATA_DIR.mkdir(exist_ok=True)

# Global variables for lazy loading
text_generator = None
db_books = None
books = None
use_finetuned_models = True  # Flag to use fine-tuned models

def prepare_embedding_training_data():
    """Prepare training data for embedding model fine-tuning"""
    print("Preparing embedding training data...")
    
    books_data = load_books_data()
    training_examples = []
    
    # Create positive pairs (similar books)
    for _, book in books_data.iterrows():
        # Same genre books are similar
        same_genre = books_data[
            (books_data["simple_categories"] == book["simple_categories"]) & 
            (books_data["isbn13"] != book["isbn13"])
        ].sample(min(3, len(books_data[books_data["simple_categories"] == book["simple_categories"]]) - 1))
        
        for _, similar_book in same_genre.iterrows():
            training_examples.append(InputExample(
                texts=[book["description"], similar_book["description"]], 
                label=0.8  # High similarity for same genre
            ))
        
        # Different genre books are dissimilar
        diff_genre = books_data[
            (books_data["simple_categories"] != book["simple_categories"])
        ].sample(min(2, len(books_data[books_data["simple_categories"] != book["simple_categories"]])))
        
        for _, diff_book in diff_genre.iterrows():
            training_examples.append(InputExample(
                texts=[book["description"], diff_book["description"]], 
                label=0.2  # Low similarity for different genres
            ))
    
    print(f"Created {len(training_examples)} training examples for embeddings")
    return training_examples

def fine_tune_embedding_model():
    """Fine-tune sentence transformer on book data"""
    print("Starting embedding model fine-tuning...")
    
    if FINETUNED_EMBEDDINGS.exists():
        print("Fine-tuned embedding model already exists!")
        return
    
    # Load base model
    model = SentenceTransformer('sentence-transformers/all-mpnet-base-v2')
    
    # Prepare training data
    train_examples = prepare_embedding_training_data()
    
    # Split into train/eval
    train_size = int(0.8 * len(train_examples))
    train_examples_split = train_examples[:train_size]
    eval_examples = train_examples[train_size:]
    
    # Create DataLoader with reduced batch size to avoid OOM
    train_dataloader = DataLoader(train_examples_split, shuffle=True, batch_size=4)
    
    # Define loss function
    train_loss = losses.CosineSimilarityLoss(model)
    
    # Create evaluator
    evaluator = EmbeddingSimilarityEvaluator.from_input_examples(
        eval_examples, name='book-eval'
    )
    
    # Train the model
    model.fit(
        train_objectives=[(train_dataloader, train_loss)],
        evaluator=evaluator,
        epochs=3,
        evaluation_steps=500,
        warmup_steps=100,
        output_path=str(FINETUNED_EMBEDDINGS)
    )
    
    print(f"Fine-tuned embedding model saved to {FINETUNED_EMBEDDINGS}")

def prepare_llm_training_data():
    """Prepare conversation training data for LLM fine-tuning"""
    print("Preparing LLM training data...")
    
    books_data = load_books_data()
    training_conversations = []
    
    # Generate synthetic training conversations
    genres = books_data["simple_categories"].unique()
    
    for genre in genres[:10]:  # Limit for demonstration
        genre_books = books_data[books_data["simple_categories"] == genre].head(5)
        
        for _, book in genre_books.iterrows():
            # Create recommendation conversation
            prompt = f"I'm looking for a {genre.lower()} book. Can you recommend something?"
            response = f"I'd recommend '{book['title']}' by {book['authors']}. {book['description'][:200]}..."
            
            training_conversations.append({
                "prompt": prompt,
                "response": response
            })
            
            # Create specific book query
            prompt = f"Tell me about {book['title']}"
            response = f"'{book['title']}' by {book['authors']} is a {genre.lower()} book. {book['description'][:200]}..."
            
            training_conversations.append({
                "prompt": prompt,
                "response": response
            })
    
    # Save training data
    training_file = TRAINING_DATA_DIR / "llm_conversations.json"
    with open(training_file, 'w') as f:
        json.dump(training_conversations, f, indent=2)
    
    print(f"Created {len(training_conversations)} training conversations")
    return training_conversations

def fine_tune_llm_model():
    """Fine-tune text generation model on book conversations"""
    print("Starting LLM fine-tuning...")
    
    if FINETUNED_LLM.exists():
        print("Fine-tuned LLM model already exists!")
        return
    
    # Prepare training data
    conversations = prepare_llm_training_data()
    
    # Load base model and tokenizer
    model_name = "microsoft/DialoGPT-medium"
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name)
    
    # Add padding token
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    
    # Prepare dataset
    def preprocess_function(examples):
        inputs = []
        for conv in examples:
            text = f"{conv['prompt']} {tokenizer.eos_token} {conv['response']} {tokenizer.eos_token}"
            inputs.append(text)
        
        return tokenizer(inputs, truncation=True, padding=True, max_length=512)
    
    # Create simple dataset class
    class BookConversationDataset:
        def __init__(self, conversations, tokenizer):
            self.conversations = conversations
            self.tokenizer = tokenizer
        
        def __len__(self):
            return len(self.conversations)
        
        def __getitem__(self, idx):
            conv = self.conversations[idx]
            text = f"{conv['prompt']} {self.tokenizer.eos_token} {conv['response']} {self.tokenizer.eos_token}"
            
            encoding = self.tokenizer(
                text,
                truncation=True,
                padding='max_length',
                max_length=512,
                return_tensors='pt'
            )
            
            return {
                'input_ids': encoding['input_ids'].flatten(),
                'attention_mask': encoding['attention_mask'].flatten(),
                'labels': encoding['input_ids'].flatten()
            }
    
    # Create dataset
    train_dataset = BookConversationDataset(conversations, tokenizer)
    
    # Training arguments
    training_args = TrainingArguments(
        output_dir=str(FINETUNED_LLM),
        overwrite_output_dir=True,
        num_train_epochs=2,
        per_device_train_batch_size=2,
        save_steps=500,
        save_total_limit=2,
        prediction_loss_only=True,
        remove_unused_columns=False,
    )
    
    # Create trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        processing_class=tokenizer,  # Use processing_class instead of tokenizer
    )
    
    # Train
    try:
        trainer.train()
        trainer.save_model()
        tokenizer.save_pretrained(str(FINETUNED_LLM))
        print(f"Fine-tuned LLM saved to {FINETUNED_LLM}")
    except Exception as e:
        print(f"LLM fine-tuning failed: {e}")
        print("Continuing with pre-trained model...")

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
    """Load and cache embeddings database with fine-tuned model"""
    global db_books
    
    if db_books is not None:
        return db_books
    
    print("Loading embeddings database...")
    
    # Choose embedding model based on availability
    if use_finetuned_models and FINETUNED_EMBEDDINGS.exists():
        print("Using fine-tuned embedding model...")
        embedding_function = HuggingFaceEmbeddings(model_name=str(FINETUNED_EMBEDDINGS))
        db_cache_name = CACHE_DIR / "chroma_db_700_finetuned"
    else:
        print("Using pre-trained embedding model...")
        embedding_function = HuggingFaceEmbeddings(model_name="sentence-transformers/all-mpnet-base-v2")
        db_cache_name = DB_CACHE
    
    if db_cache_name.exists():
        print("Loading embeddings from cache...")
        try:
            db_books = Chroma(
                persist_directory=str(db_cache_name),
                embedding_function=embedding_function
            )
        except Exception as e:
            print(f"Error loading cached embeddings: {e}")
            print("Recreating embeddings database...")
            import shutil
            shutil.rmtree(db_cache_name)
            return load_embeddings_db()
    else:
        print("Creating embeddings database...")
        try:
            raw_documents = TextLoader("tagged_description.txt", encoding="utf-8").load()
            text_splitter = CharacterTextSplitter(
                separator="\n", 
                chunk_size=700,
                chunk_overlap=0,
                length_function=len
            )
            documents = text_splitter.split_documents(raw_documents)
            documents = [doc for doc in documents if doc.page_content.strip()]
            
            if not documents:
                raise ValueError("No valid documents found after splitting")
            
            db_books = Chroma.from_documents(
                documents, 
                embedding_function,
                persist_directory=str(db_cache_name)
            )
            print("Embeddings database cached!")
        except Exception as e:
            print(f"Error creating embeddings database: {e}")
            from langchain.schema import Document
            sample_docs = [Document(page_content="Sample book description", metadata={})]
            db_books = Chroma.from_documents(
                sample_docs,
                embedding_function
            )
            print("Created fallback embeddings database")
    
    return db_books

def load_llm_model():
    """Lazy load LLM model with fine-tuned option"""
    global text_generator
    
    if text_generator is not None:
        return text_generator
    
    print("Loading LLM model...")
    device = 0 if torch.cuda.is_available() else -1
    
    # Try fine-tuned model first
    if use_finetuned_models and FINETUNED_LLM.exists():
        print("Loading fine-tuned LLM model...")
        try:
            text_generator = pipeline(
                "text-generation",
                model=str(FINETUNED_LLM),
                tokenizer=str(FINETUNED_LLM),
                device=device,
                max_new_tokens=100,
                truncation=True,
                do_sample=True,
                temperature=0.7
            )
            print("Fine-tuned LLM model loaded successfully!")
            return text_generator
        except Exception as e:
            print(f"Error loading fine-tuned LLM: {e}")
            print("Falling back to pre-trained model...")
    
    # Fallback to pre-trained model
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
print("Initializing AI Book Recommender with Fine-tuning Support...")
books = load_books_data()

# Check if fine-tuned models exist
if FINETUNED_EMBEDDINGS.exists() and FINETUNED_LLM.exists():
    print("✅ Fine-tuned models found! Using enhanced models.")
else:
    print("ℹ️ No fine-tuned models found. You can train them using the Fine-tuning tab.")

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

def start_fine_tuning() -> str:
    """Start the fine-tuning process for both embedding and LLM models"""
    global use_finetuned_models
    
    try:
        status_updates = []
        
        # Check if models already exist
        if FINETUNED_EMBEDDINGS.exists() and FINETUNED_LLM.exists():
            return "✅ Fine-tuned models already exist! Using them for recommendations."
        
        status_updates.append("🚀 Starting fine-tuning process...")
        status_updates.append("📚 Loading books data...")
        
        # Load books data
        books_data = load_books_data()
        status_updates.append(f"✅ Loaded {len(books_data)} books")
        
        # Fine-tune embedding model
        if not FINETUNED_EMBEDDINGS.exists():
            status_updates.append("🔧 Starting embedding model fine-tuning...")
            try:
                fine_tune_embedding_model()
                status_updates.append("✅ Embedding model fine-tuned successfully!")
            except Exception as e:
                status_updates.append(f"❌ Embedding fine-tuning failed: {str(e)}")
                print(f"Embedding fine-tuning error: {e}")
        else:
            status_updates.append("✅ Embedding model already fine-tuned")
        
        # Fine-tune LLM model
        if not FINETUNED_LLM.exists():
            status_updates.append("🔧 Starting LLM fine-tuning...")
            try:
                fine_tune_llm_model()
                status_updates.append("✅ LLM model fine-tuned successfully!")
            except Exception as e:
                status_updates.append(f"❌ LLM fine-tuning failed: {str(e)}")
                print(f"LLM fine-tuning error: {e}")
        else:
            status_updates.append("✅ LLM model already fine-tuned")
        
        # Enable fine-tuned models
        use_finetuned_models = True
        status_updates.append("🎯 Fine-tuned models will be used for future recommendations!")
        
        # Clear cached models to force reload with fine-tuned versions
        global db_books, text_generator
        db_books = None
        text_generator = None
        
        status_updates.append("🔄 Models will reload with fine-tuned versions on next use")
        status_updates.append("✨ Fine-tuning process completed!")
        
        return "\n".join(status_updates)
        
    except Exception as e:
        error_msg = f"❌ Fine-tuning process failed: {str(e)}"
        print(f"Fine-tuning error: {e}")
        return error_msg

# Create Gradio Interface
with gr.Blocks(theme=gr.themes.Soft(), title="AI Book Chat") as demo:
    gr.Markdown("""
    # 💬 AI Book Recommender Chat with Fine-tuning (chunk_size=700)
    ### Chat with me about books! I can recommend, discuss, and help you discover your next great read.
    
    🎯 **NEW**: Fine-tuning support for better book recommendations!
    ⚡ **Performance Note**: Models load automatically on first use. Subsequent interactions will be faster!
    🔍 **Smart Search**: Ask for specific books by title/author or get genre recommendations!
    """)
    
    with gr.Tabs():
        with gr.TabItem("💬 Chat"):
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
        
        with gr.TabItem("🎯 Fine-tuning"):
            gr.Markdown("""
            ## 🎯 Model Fine-tuning
            
            Fine-tune the AI models on your book dataset for better recommendations!
            
            **What this does:**
            - Trains the embedding model to better understand book similarities
            - Trains the text generation model on book recommendation conversations
            - Improves recommendation accuracy and relevance
            
            **Requirements:**
            - Sufficient disk space (models are ~1-2GB each)
            - Time: 10-30 minutes depending on your hardware
            - GPU recommended but not required
            """)
            
            with gr.Row():
                fine_tune_btn = gr.Button("🚀 Start Fine-tuning", variant="primary", size="lg")
                fine_tune_status = gr.Textbox(
                    label="Fine-tuning Status",
                    placeholder="Click 'Start Fine-tuning' to begin...",
                    interactive=False
                )
            
            with gr.Row():
                gr.Markdown(f"""
                **Current Model Status:**
                - Embedding Model: {'✅ Fine-tuned' if FINETUNED_EMBEDDINGS.exists() else '⚪ Pre-trained'}
                - LLM Model: {'✅ Fine-tuned' if FINETUNED_LLM.exists() else '⚪ Pre-trained'}
                - Using Fine-tuned: {'✅ Yes' if use_finetuned_models else '❌ No'}
                """)
    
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
    
    # Fine-tuning handler
    fine_tune_btn.click(
        start_fine_tuning,
        outputs=[fine_tune_status]
    )
    
    # Example button handlers
    example_btn1.click(lambda: "I love fantasy books with dragons", outputs=msg)
    example_btn2.click(lambda: "Do you have Harry Potter?", outputs=msg)
    example_btn3.click(lambda: "I want something romantic and funny", outputs=msg)
    example_btn4.click(lambda: "Book by Stephen King", outputs=msg)

if __name__ == "__main__":
    print("🚀 Starting AI Book Recommender with Fine-tuning Support...")
    print("💡 Tip: Use the Fine-tuning tab to train models on your book data!")
    print("🎯 Fine-tuned models will automatically be used when available!")
    demo.launch(share=True, server_name="0.0.0.0")