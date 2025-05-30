import pandas as pd
import numpy as np
from dotenv import load_dotenv
import os
import pickle
import joblib
from pathlib import Path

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
DB_CACHE = CACHE_DIR / "chroma_db_700"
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
                embedding_function=HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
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
    
    # Using Microsoft DialoGPT for text generation (free)
    text_generator = pipeline(
        "text-generation",
        model="microsoft/DialoGPT-medium",
        device=device,
        max_length=200,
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
    
    # Book recommendation - mở rộng detection
    book_keywords = ["recommend", "suggest", "find", "book", "want to read", "looking for"]
    genre_keywords = ["romance", "romantic", "fantasy", "mystery", "thriller", "horror", 
                     "sci-fi", "science fiction", "comedy", "funny", "drama", "adventure",
                     "historical", "biography", "non-fiction", "fiction", "classic"]
    mood_keywords = ["something", "anything", "want", "need", "looking", "searching"]
    
    # Nếu có từ khóa sách rõ ràng
    if any(word in message_lower for word in book_keywords):
        return "book_recommendation"
    
    # Nếu có genre + mood words (như "I want something romantic")
    has_genre = any(genre in message_lower for genre in genre_keywords)
    has_mood = any(mood in message_lower for mood in mood_keywords)
    if has_genre and has_mood:
        return "book_recommendation"
    
    # Nếu chỉ có genre và câu ngắn (có thể là yêu cầu recommend)
    if has_genre and len(message.split()) <= 5:
        return "book_recommendation"
    
    # Các intent khác
    elif any(word in message_lower for word in ["like", "love", "enjoy", "favorite"]):
        return "preference_positive"
    elif any(word in message_lower for word in ["dislike", "hate", "don't like", "not interested"]):
        return "preference_negative"
    elif any(word in message_lower for word in ["tell me about", "what is", "describe", "summary"]):
        return "book_info"
    elif any(word in message_lower for word in ["hello", "hi", "hey", "start"]):
        return "greeting"
    elif any(word in message_lower for word in ["thanks", "thank you", "bye", "goodbye"]):
        return "farewell"
    else:
        return "general_chat"


def generate_chatbot_response(message: str, context: str = "") -> str:
    """Generate contextual chatbot response"""
    try:
        # Lazy load the model
        generator = load_llm_model()
        
        # Create a conversational prompt
        if context:
            prompt = f"Context: {context}\nUser: {message}\nBookBot:"
        else:
            prompt = f"User: {message}\nBookBot:"
        
        response = generator(
            prompt,
            max_length=len(prompt.split()) + 50,
            num_return_sequences=1,
            temperature=0.8,
            do_sample=True,
            pad_token_id=50256,
            eos_token_id=50256
        )
        
        generated = response[0]['generated_text'].replace(prompt, "").strip()
        # Clean up the response
        bot_response = generated.split("User:")[0].strip()
        return bot_response if bot_response else "I'd be happy to help you find some great books! What kind of story are you in the mood for?"
        
    except:
        return "I'd be happy to help you find some great books! What are you looking for?"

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
    
    if intent == "preference_positive":
        # Extract genres/authors mentioned
        message_lower = message.lower()
        genres = ["fiction", "romance", "mystery", "fantasy", "science fiction", "horror", "thriller"]
        for genre in genres:
            if genre in message_lower and genre not in user_preferences["favorite_genres"]:
                user_preferences["favorite_genres"].append(genre)
    
    elif intent == "preference_negative":
        message_lower = message.lower()
        genres = ["fiction", "romance", "mystery", "fantasy", "science fiction", "horror", "thriller"]
        for genre in genres:
            if genre in message_lower and genre not in user_preferences["disliked_genres"]:
                user_preferences["disliked_genres"].append(genre)

def chat_with_bot(message: str, history: list) -> tuple:
    """Main chat function with conversational flow"""
    global conversation_history, user_preferences
    
    # Detect user intent
    intent = detect_intent(message)
    
    # Update preferences
    update_user_preferences(message, intent)
    
    # Generate response based on intent
    if intent == "greeting":
        bot_response = "Hello! I'm your AI book recommender. I'm here to help you discover amazing books tailored to your taste. What kind of story are you in the mood for today? 📚"
        books_to_show = []
    
    elif intent == "book_recommendation":
        # Show loading message for first database use
        if db_books is None:
            bot_response = "🔍 Loading book database for the first time, please wait..."
            history.append([message, bot_response])
            # Load the database
            load_embeddings_db()
            bot_response = "Database loaded! Let me find some books for you..."
        
        # Search for books
        books_found = search_books_conversational(message, limit=6)
        
        if books_found:
            # Calculate similarity statistics
            scores = [book['similarity_score'] for book in books_found if 'similarity_score' in book]
            avg_score = sum(scores) / len(scores) if scores else 0
            max_score = max(scores) if scores else 0
            
            bot_response = f"Great! I found some wonderful books for you based on '{message}'. "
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
        # Show loading message for first LLM use
        if text_generator is None:
            bot_response = "🤖 Loading AI model for the first time, please wait..."
            history.append([message, bot_response])
            # Load the model
            load_llm_model()
        
        # Generate detailed info using LLM
        context = f"User is asking about book information. Previous preferences: {user_preferences}"
        bot_response = generate_chatbot_response(message, context)
        books_to_show = []
    
    elif intent == "preference_positive" or intent == "preference_negative":
        bot_response = f"Thanks for letting me know! I'll keep that in mind for future recommendations. "
        if user_preferences["favorite_genres"]:
            bot_response += f"So far I know you like: {', '.join(user_preferences['favorite_genres'])}. "
        bot_response += "What would you like to read next?"
        books_to_show = []
    
    elif intent == "farewell":
        bot_response = "Thank you for chatting with me! I hope you find some amazing books to read. Come back anytime for more recommendations! 📖✨"
        books_to_show = []
    
    else:
        # General conversation - may need LLM
        if text_generator is None:
            bot_response = "🤖 Loading AI model for the first time, please wait..."
            history.append([message, bot_response])
            # Load the model
            load_llm_model()
        
        context = f"This is a book recommendation chatbot. User preferences: {user_preferences}. Keep responses book-related and helpful."
        bot_response = generate_chatbot_response(message, context)
        books_to_show = []
    
    # Update conversation history
    conversation_history.append({"user": message, "bot": bot_response, "intent": intent})
    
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

# Create Gradio Interface
with gr.Blocks(theme=gr.themes.Soft(), title="AI Book Chat") as demo:
    gr.Markdown("""
    # 💬 AI Book Recommender Chat (chunk_size=700)
    ### Chat with me about books! I can recommend, discuss, and help you discover your next great read.
    
    ⚡ **Performance Note**: Models load automatically on first use. Subsequent interactions will be faster!
    🎯 **New Feature**: Now showing similarity scores for each recommendation!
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
        example_btn2 = gr.Button("Recommend a mystery novel", size="sm") 
        example_btn3 = gr.Button("I want something romantic and funny", size="sm")
        example_btn4 = gr.Button("Tell me about sci-fi classics", size="sm")
    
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
    example_btn2.click(lambda: "Recommend a mystery novel", outputs=msg)
    example_btn3.click(lambda: "I want something romantic and funny", outputs=msg)
    example_btn4.click(lambda: "Tell me about sci-fi classics", outputs=msg)

if __name__ == "__main__":
    print("🚀 Starting AI Book Recommender with chunk_size=700...")
    print("💡 Tip: The app will be much faster on subsequent uses!")
    print("🎯 New: Similarity scores will be displayed for each recommendation!")
    demo.launch(share=True, server_name="0.0.0.0")