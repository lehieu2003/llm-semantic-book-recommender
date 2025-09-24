# Book Recommendation API

This is a FastAPI backend for the semantic book recommendation system using BERT embeddings.

## Project Structure

```
backend/
│
├── app/                    # Main application package
│   ├── api/                # API routes and endpoints
│   │   ├── endpoints/      # API endpoint modules
│   │   └── api.py          # API router configuration
│   │
│   ├── core/               # Core application settings
│   │   └── config.py       # Application configuration
│   │
│   ├── models/             # Database models
│   ├── schemas/            # Pydantic schemas for validation
│   ├── services/           # Business logic services
│   └── main.py             # FastAPI application instance
│
├── scripts/                # Utility scripts
│   └── test_api.py         # Script to test the API
│
├── tests/                  # Test modules
│   └── test_api.py         # API tests
│
├── main.py                 # Application entry point
├── requirements.txt        # Project dependencies
└── README.md               # Project documentation
```

## Features

- RESTful API for book recommendations
- BERT-based semantic search for book recommendations
- Cross-origin resource sharing (CORS) enabled for frontend integration
- Data validation using Pydantic models
- Interactive API documentation

## Getting Started

### Prerequisites

- Python 3.10+
- pip

### Installation

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Run the server:

```bash
python main.py
```

The API will be available at `http://localhost:8000`

## API Documentation

After starting the server, you can access:

- Interactive API documentation: `http://localhost:8000/docs`
- Alternative API documentation: `http://localhost:8000/redoc`

## API Endpoints

- `GET /`: Root endpoint with welcome message
- `GET /api/v1/health`: Health check endpoint
- `GET /api/v1/books/`: Get all books
- `GET /api/v1/books/{book_id}`: Get a specific book by ID
- `POST /api/v1/recommendations/`: Get book recommendations based on a query

## Testing

Run the test script to check if the API is working properly:

```bash
python scripts/test_api.py
```

## Integration with BERT Embeddings

The recommendation system uses BERT embeddings to find semantically similar books based on user queries. This involves:

1. Loading pre-trained BERT embeddings for books
2. Computing similarity between query embeddings and book embeddings
3. Returning the most similar books as recommendations

## Development

To modify the API:

1. Edit files in the `app` directory to add or modify functionality
2. Use the modular structure to extend the API with new features
3. Add tests to ensure the API works as expected

## Next Steps

- [ ] Implement database integration with SQLAlchemy
- [ ] Add user authentication
- [ ] Add rate limiting
- [ ] Configure for production deployment

## API Endpoints

- `GET /`: Root endpoint with welcome message
- `GET /health`: Health check endpoint
- `GET /books`: Get all books
- `GET /books/{book_id}`: Get a specific book by ID
- `POST /recommend`: Get book recommendations based on a query

## Integration with BERT Embeddings

The recommendation system will use BERT embeddings to find semantically similar books based on user queries. This involves:

1. Loading pre-trained BERT embeddings for books
2. Computing similarity between query embeddings and book embeddings
3. Returning the most similar books as recommendations

## Development

To modify the API:

1. Edit `main.py` to add or modify endpoints
2. Implement actual recommendation logic by integrating with the BERT embedding functionality
3. Connect to your book database instead of using sample data

## Next Steps

- [ ] Implement actual recommendation logic using BERT embeddings
- [ ] Connect to a database for book data
- [ ] Add user authentication
- [ ] Add rate limiting
- [ ] Configure for production deployment
