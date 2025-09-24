from sentence_transformers import SentenceTransformer

bert_model = None

def init_bert_model(app): # Add app argument
    global bert_model
    if bert_model is None:
        # Use app.config instead of current_app.config
        model_name = app.config.get('BERT_MODEL_NAME', 'bert-base-uncased')
        print(f"🤖 Loading BERT model from service: {model_name}") # Clarified print statement
        bert_model = SentenceTransformer(model_name)
        print("✅ BERT model loaded successfully via service") # Clarified print statement

def get_embedding(text: str, app_context=None):
    global bert_model
    if bert_model is None:
        if app_context:
            init_bert_model(app_context) # Pass app_context if model needs init here
        else:
            # This case should ideally not happen if init_bert_model is called at startup.
            # If it can, a way to get the app context or a default model name is needed.
            print("⚠️ BERT model not initialized and no app context provided to get_embedding. Attempting fallback.")
            # Fallback or raise error - for now, let's assume init_bert_model was called at startup.
            # If direct calls to get_embedding can happen before app is fully set up, this needs more robust handling.
            raise RuntimeError("BERT model not initialized. Call init_bert_model first.")
    try:
        embedding = bert_model.encode([text], convert_to_tensor=False, show_progress_bar=False)
        return embedding[0].tolist()
    except Exception as e:
        print(f"❌ Error generating embedding: {e}")
        # app_context.logger.error(f"Error generating embedding: {e}") if app_context and hasattr(app_context, 'logger')
        return None
