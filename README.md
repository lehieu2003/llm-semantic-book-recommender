# 📚 Semantic Book Recommender with LLMs

A sophisticated book recommendation system powered by Large Language Models (LLMs) that uses semantic search, text classification, and sentiment analysis to provide personalized book recommendations.

## 🎯 Project Overview

This project demonstrates how to build an intelligent book recommendation system using modern NLP techniques and LLMs. The system goes beyond traditional keyword-based search by understanding the semantic meaning of user queries and book descriptions to provide more accurate and contextual recommendations.

## ✨ Features

### 🔍 **Dual-Mode Semantic Vector Search**

- **Exact Book Search**: Optimized for finding specific titles or series
- **Thematic Search**: Enhanced embeddings for theme/genre-based recommendations
- Natural language queries (e.g., "a book about a person seeking revenge")
- Vector embeddings for semantic similarity matching
- ChromaDB integration for efficient vector storage and retrieval

### 🏷️ **Intelligent Text Classification**

- Zero-shot classification using LLMs
- Automatic categorization of books as "fiction" or "non-fiction"
- Filterable facets for enhanced user experience

### 😊 **Emotion & Sentiment Analysis**

- Advanced sentiment analysis using state-of-the-art LLMs
- Emotion extraction (suspense, joy, sadness, etc.)
- Tone-based book sorting and filtering

### 🖥️ **Interactive Web Interface**

- User-friendly Gradio-based dashboard
- Real-time book recommendations
- Multiple filtering and sorting options

## 🚀 Getting Started

### Prerequisites

- Python 3.11 or higher
- OpenAI API key
- Internet connection for downloading data

### Installation

1. **Clone the repository**

   ```bash
   git clone <repository-url>
   cd llm-semantic-book-recommender
   ```

2. **Create a virtual environment**

   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   Create a `.env` file in the root directory:

   ```
   OPENAI_API_KEY=your_openai_api_key_here
   ```

5. **Download the dataset**
   The project uses book data from Kaggle. Follow the instructions in the notebooks to download and prepare the data.

## 📖 Usage

### Running the Jupyter Notebooks

Execute the notebooks in the following order:

1. **Data Exploration & Cleaning**

   ```bash
   jupyter notebook data-exploration.ipynb
   ```

2. **Vector Search Setup**

   ```bash
   jupyter notebook vector-search.ipynb
   ```

3. **Text Classification**

   ```bash
   jupyter notebook text-classification.ipynb
   ```

4. **Sentiment Analysis**
   ```bash
   jupyter notebook sentiment-analysis.ipynb
   ```

### Launching the Web Application

```bash
python gradio-dashboard.py
```

The application will be available at `http://localhost:7860`

## 📁 Project Structure

```
llm-semantic-book-recommender/
├── data-exploration.ipynb      # Data cleaning and preprocessing
├── vector-search.ipynb         # Semantic search implementation
├── text-classification.ipynb   # Zero-shot classification
├── sentiment-analysis.ipynb    # Emotion and sentiment analysis
├── gradio-dashboard.py         # Web application
├── requirements.txt            # Project dependencies
├── .env                        # Environment variables (create this)
├── .gitignore                 # Git ignore rules
└── README.md                  # Project documentation
```

## 🛠️ Dependencies

The project requires the following Python packages:

- **Data Processing**: `pandas`, `matplotlib`, `seaborn`
- **ML & NLP**: `transformers`, `langchain-community`, `langchain-opencv`
- **Vector Database**: `langchain-chroma`
- **Web Interface**: `gradio`
- **Development**: `notebook`, `ipywidgets`
- **Utilities**: `kagglehub`, `python-dotenv`

See `requirements.txt` for complete version specifications.

## 🎓 Learning Objectives

By completing this project, you will learn:

- How to clean and preprocess text data for NLP tasks
- Building and querying vector databases for semantic search
- Implementing zero-shot classification with LLMs
- Performing sentiment and emotion analysis
- Creating interactive web applications with Gradio
- Best practices for LLM-powered applications

## 🔧 Troubleshooting

### Common Issues

1. **API Key Errors**: Ensure your OpenAI API key is correctly set in the `.env` file
2. **Memory Issues**: The vector database can be memory-intensive; consider reducing dataset size for testing
3. **Package Conflicts**: Use a fresh virtual environment to avoid dependency conflicts

### Performance Tips

- Use GPU acceleration if available for faster embedding generation
- Consider caching embeddings to avoid recomputation
- Optimize vector database queries for better performance

## 📋 Database Migration for Improved Search

To improve search accuracy, the system uses separate embedding approaches for exact book searches and thematic searches.

### Setting Up Thematic Embeddings

1. **Run the database migration script**

   ```bash
   python db/create_thematic_embeddings.py
   ```

   This script will either:

   - Add an `embedding_type` column to the existing embeddings table, or
   - Create a separate table for thematic embeddings

2. **Generate thematic embeddings**

   ```bash
   python db/create_thematic_embeddings_data.py
   ```

   This will create optimized embeddings specifically for thematic searches.

### Using Dual-Mode Search

The system automatically determines whether a search is:

- **Exact Search**: Looking for specific titles/series by name
- **Thematic Search**: Looking for books with similar themes/genres

## 🤝 Contributing

Contributions are welcome! Please feel free to submit issues, feature requests, or pull requests.

## 📄 License

This project is part of the freeCodeCamp course materials. Please refer to the original course for licensing information.

## 🎬 Course Information

This project is based on the freeCodeCamp course: **"Build a Semantic Book Recommender with LLMs – Full Course"**

For detailed explanations and step-by-step guidance, please refer to the original course materials.

---

**Happy Coding! 🚀**
