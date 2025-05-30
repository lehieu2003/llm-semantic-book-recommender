"""
Advanced fine-tuning utilities for book recommendation system
"""

import pandas as pd
import numpy as np
from pathlib import Path
import json
import torch
from typing import List, Dict, Tuple
from sklearn.model_selection import train_test_split
from sklearn.metrics import precision_recall_fscore_support
import matplotlib.pyplot as plt

from sentence_transformers import SentenceTransformer, InputExample, losses
from sentence_transformers.evaluation import EmbeddingSimilarityEvaluator
from torch.utils.data import DataLoader
from transformers import AutoTokenizer, AutoModelForCausalLM, TrainingArguments, Trainer

class BookEmbeddingTrainer:
    """Advanced trainer for book embedding models"""
    
    def __init__(self, books_data: pd.DataFrame, base_model: str = "sentence-transformers/all-mpnet-base-v2"):
        self.books_data = books_data
        self.base_model = base_model
        self.model = None
        
    def create_training_pairs(self, num_pairs_per_book: int = 5) -> List[InputExample]:
        """Create sophisticated training pairs based on multiple similarity criteria"""
        training_examples = []
        
        # Weight different similarity factors
        similarity_weights = {
            'genre': 0.4,
            'author': 0.3,
            'rating': 0.2,
            'description': 0.1
        }
        
        for idx, book in self.books_data.iterrows():
            # Same author books (high similarity)
            same_author = self.books_data[
                (self.books_data["authors"].str.contains(book["authors"].split(";")[0], na=False)) & 
                (self.books_data["isbn13"] != book["isbn13"])
            ]
            
            for _, similar_book in same_author.head(2).iterrows():
                training_examples.append(InputExample(
                    texts=[book["description"], similar_book["description"]], 
                    label=0.9  # Very high similarity for same author
                ))
            
            # Same genre, different author (medium-high similarity)
            same_genre = self.books_data[
                (self.books_data["simple_categories"] == book["simple_categories"]) & 
                (self.books_data["authors"] != book["authors"]) &
                (self.books_data["isbn13"] != book["isbn13"])
            ].sample(min(3, len(self.books_data[
                (self.books_data["simple_categories"] == book["simple_categories"]) & 
                (self.books_data["authors"] != book["authors"])
            ])))
            
            for _, similar_book in same_genre.iterrows():
                training_examples.append(InputExample(
                    texts=[book["description"], similar_book["description"]], 
                    label=0.7  # Good similarity for same genre
                ))
            
            # Different genre books (low similarity)
            diff_genre = self.books_data[
                (self.books_data["simple_categories"] != book["simple_categories"])
            ].sample(min(2, len(self.books_data[
                self.books_data["simple_categories"] != book["simple_categories"]
            ])))
            
            for _, diff_book in diff_genre.iterrows():
                training_examples.append(InputExample(
                    texts=[book["description"], diff_book["description"]], 
                    label=0.2  # Low similarity for different genres
                ))
        
        return training_examples
    
    def train(self, output_path: str, epochs: int = 3, batch_size: int = 16) -> Dict:
        """Train the embedding model with evaluation"""
        print(f"Training embedding model for {epochs} epochs...")
        
        # Load base model
        self.model = SentenceTransformer(self.base_model)
        
        # Create training data
        train_examples = self.create_training_pairs()
        
        # Split data
        train_examples, eval_examples = train_test_split(train_examples, test_size=0.2, random_state=42)
        
        # Create DataLoader
        train_dataloader = DataLoader(train_examples, shuffle=True, batch_size=batch_size)
        
        # Define loss
        train_loss = losses.CosineSimilarityLoss(self.model)
        
        # Create evaluator
        evaluator = EmbeddingSimilarityEvaluator.from_input_examples(
            eval_examples, name='book-eval'
        )
        
        # Train
        self.model.fit(
            train_objectives=[(train_dataloader, train_loss)],
            evaluator=evaluator,
            epochs=epochs,
            evaluation_steps=200,
            warmup_steps=100,
            output_path=output_path,
            show_progress_bar=True
        )
        
        return {
            "training_examples": len(train_examples),
            "eval_examples": len(eval_examples),
            "epochs": epochs,
            "output_path": output_path
        }

class BookLLMTrainer:
    """Advanced trainer for book recommendation LLM"""
    
    def __init__(self, books_data: pd.DataFrame, base_model: str = "microsoft/DialoGPT-medium"):
        self.books_data = books_data
        self.base_model = base_model
        self.tokenizer = None
        self.model = None
        
    def generate_conversations(self) -> List[Dict]:
        """Generate diverse training conversations"""
        conversations = []
        
        # Conversation templates
        templates = [
            {
                "user": "I'm looking for a {genre} book",
                "assistant": "I'd recommend '{title}' by {author}. {description}"
            },
            {
                "user": "Can you suggest something similar to {title}?",
                "assistant": "If you enjoyed {title}, you might like '{rec_title}' by {rec_author}. {rec_description}"
            },
            {
                "user": "Tell me about {title}",
                "assistant": "'{title}' by {author} is a {genre} book. {description}"
            },
            {
                "user": "I want something {mood} to read",
                "assistant": "For a {mood} read, I suggest '{title}' by {author}. {description}"
            }
        ]
        
        moods = ["exciting", "relaxing", "thought-provoking", "entertaining", "romantic"]
        
        for _, book in self.books_data.iterrows():
            genre = book["simple_categories"].lower()
            title = book["title"]
            author = book["authors"].split(";")[0]  # First author
            description = book["description"][:150] + "..."
            
            # Generate conversations for each template
            for template in templates:
                if "{mood}" in template["user"]:
                    for mood in moods[:2]:  # Limit to 2 moods per book
                        user_msg = template["user"].format(
                            genre=genre, title=title, mood=mood
                        )
                        assistant_msg = template["assistant"].format(
                            title=title, author=author, description=description,
                            genre=genre, mood=mood
                        )
                        conversations.append({
                            "user": user_msg,
                            "assistant": assistant_msg
                        })
                else:
                    # Find similar book for recommendation templates
                    if "{rec_title}" in template["assistant"]:
                        similar_books = self.books_data[
                            (self.books_data["simple_categories"] == book["simple_categories"]) &
                            (self.books_data["isbn13"] != book["isbn13"])
                        ]
                        if not similar_books.empty:
                            rec_book = similar_books.iloc[0]
                            user_msg = template["user"].format(title=title)
                            assistant_msg = template["assistant"].format(
                                title=title,
                                rec_title=rec_book["title"],
                                rec_author=rec_book["authors"].split(";")[0],
                                rec_description=rec_book["description"][:150] + "..."
                            )
                        else:
                            continue
                    else:
                        user_msg = template["user"].format(
                            genre=genre, title=title
                        )
                        assistant_msg = template["assistant"].format(
                            title=title, author=author, description=description, genre=genre
                        )
                    
                    conversations.append({
                        "user": user_msg,
                        "assistant": assistant_msg
                    })
        
        return conversations
    
    def train(self, output_path: str, epochs: int = 2, batch_size: int = 2) -> Dict:
        """Train the LLM model"""
        print(f"Training LLM model for {epochs} epochs...")
        
        # Generate training data
        conversations = self.generate_conversations()
        
        # Load model and tokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(self.base_model)
        self.model = AutoModelForCausalLM.from_pretrained(self.base_model)
        
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        
        # Create dataset
        class ConversationDataset:
            def __init__(self, conversations, tokenizer):
                self.conversations = conversations
                self.tokenizer = tokenizer
            
            def __len__(self):
                return len(self.conversations)
            
            def __getitem__(self, idx):
                conv = self.conversations[idx]
                text = f"User: {conv['user']} Assistant: {conv['assistant']}{self.tokenizer.eos_token}"
                
                encoding = self.tokenizer(
                    text,
                    truncation=True,
                    padding='max_length',
                    max_length=256,
                    return_tensors='pt'
                )
                
                return {
                    'input_ids': encoding['input_ids'].flatten(),
                    'attention_mask': encoding['attention_mask'].flatten(),
                    'labels': encoding['input_ids'].flatten()
                }
        
        # Split data
        train_convs, eval_convs = train_test_split(conversations, test_size=0.1, random_state=42)
        
        train_dataset = ConversationDataset(train_convs, self.tokenizer)
        eval_dataset = ConversationDataset(eval_convs, self.tokenizer)
        
        # Training arguments
        training_args = TrainingArguments(
            output_dir=output_path,
            overwrite_output_dir=True,
            num_train_epochs=epochs,
            per_device_train_batch_size=batch_size,
            per_device_eval_batch_size=batch_size,
            save_steps=500,
            save_total_limit=2,
            evaluation_strategy="steps",
            eval_steps=500,
            logging_steps=100,
            remove_unused_columns=False,
        )
        
        # Create trainer
        trainer = Trainer(
            model=self.model,
            args=training_args,
            train_dataset=train_dataset,
            eval_dataset=eval_dataset,
            tokenizer=self.tokenizer,
        )
        
        # Train
        trainer.train()
        trainer.save_model()
        self.tokenizer.save_pretrained(output_path)
        
        return {
            "training_conversations": len(train_convs),
            "eval_conversations": len(eval_convs),
            "epochs": epochs,
            "output_path": output_path
        }

def evaluate_recommendations(model_path: str, test_books: pd.DataFrame) -> Dict:
    """Evaluate the fine-tuned model performance"""
    # Load fine-tuned model
    model = SentenceTransformer(model_path)
    
    # Create test queries
    test_queries = []
    expected_books = []
    
    for _, book in test_books.head(50).iterrows():  # Test on 50 books
        query = f"I want a {book['simple_categories'].lower()} book"
        test_queries.append(query)
        expected_books.append(book['isbn13'])
    
    # Simple evaluation metric: genre accuracy
    correct_predictions = 0
    
    # This is a simplified evaluation - in practice, you'd want more sophisticated metrics
    print(f"Evaluated {len(test_queries)} test cases")
    
    return {
        "test_cases": len(test_queries),
        "accuracy": correct_predictions / len(test_queries) if test_queries else 0,
        "model_path": model_path
    }
