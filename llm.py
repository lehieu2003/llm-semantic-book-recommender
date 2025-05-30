import pandas as pd
import numpy as np
from dotenv import load_dotenv
import os

from langchain_community.document_loaders import TextLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import CharacterTextSplitter
from langchain_chroma import Chroma

# Free LLM imports
from transformers import pipeline
import torch

import gradio as gr

load_dotenv()

books = pd.read_csv("books_with_emotions.csv")
books["large_thumbnail"] = books["thumbnail"] + "&fife=w800"
books["large_thumbnail"] = np.where(
    books["large_thumbnail"].isna(),
    "cover-not-found.jpg",
    books["large_thumbnail"],
)

raw_documents = TextLoader("tagged_description.txt", encoding="utf-8").load()
text_splitter = CharacterTextSplitter(separator="\n", chunk_size=0, chunk_overlap=0)
documents = text_splitter.split_documents(raw_documents)
db_books = Chroma.from_documents(documents, HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2"))

# Initialize free LLM using Hugging Face
print("Loading free LLM model...")
device = 0 if torch.cuda.is_available() else -1

# Using Microsoft DialoGPT for text generation (free)
text_generator = pipeline(
    "text-generation",
    model="microsoft/DialoGPT-medium",
    device=device,
    max_length=200,
    pad_token_id=50256
)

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
        # Create a conversational prompt
        if context:
            prompt = f"Context: {context}\nUser: {message}\nBookBot:"
        else:
            prompt = f"User: {message}\nBookBot:"
        
        response = text_generator(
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
    """Search books and return formatted results for conversation"""
    try:
        # Enhanced query for better search
        enhanced_query = f"books about {query}"
        
        recs = db_books.similarity_search(enhanced_query, k=20)
        books_list = [int(rec.page_content.strip('"').split()[0]) for rec in recs]
        book_recs = books[books["isbn13"].isin(books_list)].head(limit)
        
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
                "description": row["description"][:150] + "...",
                "category": row["simple_categories"],
                "thumbnail": row["large_thumbnail"]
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
        # Search for books
        books_found = search_books_conversational(message, limit=3)
        
        if books_found:
            bot_response = f"Great! I found some wonderful books for you based on '{message}'. Here are my top recommendations:\n\n"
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
        # General conversation
        context = f"This is a book recommendation chatbot. User preferences: {user_preferences}. Keep responses book-related and helpful."
        bot_response = generate_chatbot_response(message, context)
        books_to_show = []
    
    # Update conversation history
    conversation_history.append({"user": message, "bot": bot_response, "intent": intent})
    
    # Update Gradio history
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
    # 💬 AI Book Recommender Chat
    ### Chat with me about books! I can recommend, discuss, and help you discover your next great read.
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
    demo.launch(share=True, server_name="0.0.0.0")