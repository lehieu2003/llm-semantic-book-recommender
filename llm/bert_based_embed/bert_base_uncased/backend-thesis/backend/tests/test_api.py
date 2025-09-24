import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture
def client():
    """
    Test client for the FastAPI application.
    """
    with TestClient(app) as client:
        yield client

def test_health_check(client):
    """
    Test the health check endpoint.
    """
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

def test_get_books(client):
    """
    Test getting all books.
    """
    response = client.get("/api/v1/books/")
    assert response.status_code == 200
    assert len(response.json()) > 0

def test_get_book(client):
    """
    Test getting a book by ID.
    """
    response = client.get("/api/v1/books/1")
    assert response.status_code == 200
    assert response.json()["id"] == 1

def test_book_not_found(client):
    """
    Test getting a non-existent book.
    """
    response = client.get("/api/v1/books/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Book not found"

def test_recommendations(client):
    """
    Test getting recommendations.
    """
    payload = {
        "query": "A book about love and tragedy",
        "num_results": 2
    }
    response = client.post("/api/v1/recommendations/", json=payload)
    assert response.status_code == 200
    assert len(response.json()["books"]) <= 2
    assert response.json()["query"] == payload["query"]
