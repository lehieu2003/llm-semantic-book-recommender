import pandas as pd
import numpy as np
from dotenv import load_dotenv
import os
import pickle
import joblib
from pathlib import Path
import torch
from transformers import AutoTokenizer, AutoModel
import gradio as gr
from transformers import pipeline
import shutil
from sklearn.metrics.pairwise import cosine_similarity

load_dotenv()

# HuggingFace configuration
HUGGINGFACE_API_TOKEN = os.getenv("HUGGINGFACEHUB_API_TOKEN")
if not HUGGINGFACE_API_TOKEN:
    raise ValueError("HUGGINGFACEHUB_API_TOKEN environment variable is required")
  
os.environ["HUGGINGFACEHUB_API_TOKEN"] = HUGGINGFACE_API_TOKEN

class BERTEmbeddings:
    """Custom BERT embeddings class using transformers directly"""
    
    def __init__(self, model_name="bert-base-uncased"):
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.tokenizer = AutoTokenizer.from_pretrained(model_name, token=HUGGINGFACE_API_TOKEN)
        self.model = AutoModel.from_pretrained(model_name, token=HUGGINGFACE_API_TOKEN)
        self.model.to(self.device)
        self.model.eval()
        print(f"BERT model loaded on {self.device}")
    
    def encode_text(self, text):
        """Encode single text to embedding"""
        # Tokenize
        inputs = self.tokenizer(
            text, 
            return_tensors='pt', 
            max_length=512, 
            truncation=True, 
            padding=True
        ).to(self.device)
        
        # Get embeddings
        with torch.no_grad():
            outputs = self.model(**inputs)
            # Use [CLS] token embedding (first token)
            embeddings = outputs.last_hidden_state[:, 0, :].cpu().numpy()
        
        return embeddings[0]  # Return single embedding vector
    
    def encode_texts(self, texts):
        """Encode multiple texts to embeddings"""
        embeddings = []
        for text in texts:
            embeddings.append(self.encode_text(text))
        return np.array(embeddings)

class SimpleVectorDB:
    """Simple vector database for book embeddings"""
    
    def __init__(self, embeddings_model):
        self.embeddings_model = embeddings_model
        self.documents = []
        self.embeddings = None
    
    def add_documents(self, texts):
        """Add documents and create embeddings"""
        print(f"Creating embeddings for {len(texts)} documents...")
        self.documents = texts
        
        # Create embeddings for all documents
        embeddings_list = []
        for i, text in enumerate(texts):
            if i % 100 == 0:
                print(f"Processing document {i+1}/{len(texts)}")
            embedding = self.embeddings_model.encode_text(text)
            embeddings_list.append(embedding)
        
        self.embeddings = np.array(embeddings_list)
        print("Embeddings created successfully!")
    
    def similarity_search(self, query, k=5):
        """Search for similar documents"""
        if self.embeddings is None:
            return []
        
        # Encode query
        query_embedding = self.embeddings_model.encode_text(query)
        query_embedding = query_embedding.reshape(1, -1)
        
        # Calculate similarities
        similarities = cosine_similarity(query_embedding, self.embeddings)[0]
        
        # Get top k indices
        top_indices = np.argsort(similarities)[::-1][:k]
        
        # Return documents with similarity scores
        results = []
        for idx in top_indices:
            results.append({
                'document': self.documents[idx],
                'similarity': similarities[idx]
            })
        
        return results
    
    def save(self, cache_path):
        """Save embeddings to cache"""
        cache_data = {
            'documents': self.documents,
            'embeddings': self.embeddings
        }
        with open(cache_path, 'wb') as f:
            pickle.dump(cache_data, f)
    
    def load(self, cache_path):
        """Load embeddings from cache"""
        with open(cache_path, 'rb') as f:
            cache_data = pickle.load(f)
        self.documents = cache_data['documents']
        self.embeddings = cache_data['embeddings']

# Cache directories
CACHE_DIR = Path("cache")
CACHE_DIR.mkdir(exist_ok=True)
BOOKS_CACHE = CACHE_DIR / "books_processed.pkl"
EMBEDDINGS_CACHE = CACHE_DIR / "bert_embeddings.pkl"
MODEL_CACHE = CACHE_DIR / "llm_model.pkl"

# Global variables for lazy loading
text_generator = None
vector_db = None
bert_model = None
books = None

def get_bert_model():
    """Get BERT model instance"""
    global bert_model
    if bert_model is None:
        print("Loading BERT model...")
        bert_model = BERTEmbeddings("bert-base-uncased")
    return bert_model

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
    """Load and cache BERT embeddings database"""
    global vector_db
    
    if vector_db is not None:
        return vector_db
    
    print("Loading BERT embeddings database...")
    
    # Initialize BERT model and vector DB
    bert_model = get_bert_model()
    vector_db = SimpleVectorDB(bert_model)
    
    if EMBEDDINGS_CACHE.exists():
        print("Loading embeddings from cache...")
        try:
            vector_db.load(EMBEDDINGS_CACHE)
            print("Embeddings loaded from cache!")
        except Exception as e:
            print(f"Error loading cached embeddings: {e}")
            print("Recreating embeddings database...")
            # Remove corrupted cache and recreate
            if EMBEDDINGS_CACHE.exists():
                EMBEDDINGS_CACHE.unlink()
            return load_embeddings_db()
    else:
        print("Creating BERT embeddings database for first time...")
        try:
            # Load documents
            with open("tagged_description.txt", "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            # Clean and filter documents
            documents = []
            for line in lines:
                line = line.strip()
                if line and len(line) > 10:  # Filter out very short lines
                    documents.append(line)
            
            if not documents:
                raise ValueError("No valid documents found in tagged_description.txt")
            
            print(f"Found {len(documents)} valid documents")
            
            # Create embeddings
            vector_db.add_documents(documents)
            
            # Cache the embeddings
            vector_db.save(EMBEDDINGS_CACHE)
            print("BERT embeddings database cached!")
            
        except Exception as e:
            print(f"Error creating embeddings database: {e}")
            # Fallback: create simple database with sample data
            sample_docs = ["Sample book description about fantasy adventure"]
            vector_db.add_documents(sample_docs)
            print("Created fallback embeddings database")
    
    return vector_db

def load_llm_model():
    """Lazy load LLM model"""
    global text_generator
    
    if text_generator is not None:
        return text_generator
    
    print("Loading LLM model...")
    device = 0 if torch.cuda.is_available() else -1
    
    # Using a better HuggingFace model for text generation
    try:
        text_generator = pipeline(
            "text-generation",
            model="microsoft/DialoGPT-medium",
            device=device,
            max_length=200,
            pad_token_id=50256,
            use_auth_token=HUGGINGFACE_API_TOKEN
        )
    except Exception as e:
        print(f"Error loading DialoGPT: {e}")
        # Fallback to a simpler model
        text_generator = pipeline(
            "text-generation",
            model="gpt2",
            device=device,
            max_length=200,
            pad_token_id=50256
        )
    
    print("LLM model loaded!")
    return text_generator

# Initialize only essential data at startup
print("Initializing AI Book Recommender with BERT...")
books = load_books_data()
print("Ready! BERT model will load on first use.")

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
    
    if any(word in message_lower for word in ["recommend", "suggest", "find", "book", "want to read"]):
        return "book_recommendation"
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

def search_books_conversational(query: str, limit: int = 5) -> list:
    """Search books using BERT embeddings and return formatted results"""
    try:
        # Lazy load the database
        db = load_embeddings_db()
        books_data = load_books_data()
        
        # Enhanced query for better search
        enhanced_query = f"books about {query}"
        
        # Search using BERT embeddings
        search_results = db.similarity_search(enhanced_query, k=20)
        
        # Extract book IDs from results
        books_list = []
        for result in search_results:
            try:
                # Extract ISBN from document text (first token)
                doc_text = result['document'].strip('"')
                isbn = int(doc_text.split()[0])
                books_list.append(isbn)
            except (ValueError, IndexError):
                continue
        
        # Get book recommendations
        book_recs = books_data[books_data["isbn13"].isin(books_list)].head(limit)
        
        results = []
        for _, row in book_recs.iterrows():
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
                "thumbnail": row["large_thumbnail"]
            }
            results.append(book_info)
        
        return results
    except Exception as e:
        print(f"Search error: {e}")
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
        bot_response = "Hello! I'm your AI book recommender powered by BERT embeddings. I'm here to help you discover amazing books tailored to your taste. What kind of story are you in the mood for today? 📚"
        books_to_show = []
    
    elif intent == "book_recommendation":
        # Show loading message for first database use
        if vector_db is None:
            bot_response = "🔍 Loading BERT model and creating embeddings database for the first time, please wait..."
            history.append([message, bot_response])
            # Load the database
            load_embeddings_db()
            bot_response = "BERT embeddings loaded! Let me find some books for you..."
        
        # Search for books
        books_found = search_books_conversational(message, limit=6)
        
        if books_found:
            bot_response = f"Great! I found some wonderful books for you using BERT semantic search based on '{message}'. Here are my top recommendations:\n\n"
            books_to_show = []
            
            for i, book in enumerate(books_found, 1):
                bot_response += f"**{i}. {book['title']}** by {book['authors']}\n"
                bot_response += f"*{book['category']}* - {book['description']}\n\n"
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
        bot_response = f"Thanks for letting me know! I'll keep that in mind for future BERT-powered recommendations. "
        if user_preferences["favorite_genres"]:
            bot_response += f"So far I know you like: {', '.join(user_preferences['favorite_genres'])}. "
        bot_response += "What would you like to read next?"
        books_to_show = []
    
    elif intent == "farewell":
        bot_response = "Thank you for chatting with me! I hope you found some amazing books through BERT semantic search. Come back anytime for more recommendations! 📖✨"
        books_to_show = []
    
    else:
        # General conversation - may need LLM
        if text_generator is None:
            bot_response = "🤖 Loading AI model for the first time, please wait..."
            history.append([message, bot_response])
            # Load the model
            load_llm_model()
        
        context = f"This is a book recommendation chatbot using BERT embeddings. User preferences: {user_preferences}. Keep responses book-related and helpful."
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
with gr.Blocks(theme=gr.themes.Soft(), title="BERT Book Chat") as demo:
    gr.Markdown("""
    # 💬 AI Book Recommender Chat (BERT-Powered)
    ### Chat with me about books! I use BERT embeddings for semantic understanding and can recommend, discuss, and help you discover your next great read.
    
    ⚡ **Performance Note**: BERT model (440MB) loads automatically on first use. Subsequent interactions will be faster!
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
            gr.Markdown("### 📚 BERT-Recommended Books")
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
    print("🚀 Starting BERT-Powered AI Book Recommender...")
    print("💡 Tip: BERT model will take longer to load first time but will be much faster afterwards!")
    demo.launch(share=True, server_name="0.0.0.0")