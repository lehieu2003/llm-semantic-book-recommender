import uvicorn
import sys
import os
from dotenv import load_dotenv

load_dotenv()
# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), ".")))

def main():
    """
    Run the FastAPI application.
    """
    print("\n=== Book Recommendation API Server ===")
    print("API Documentation available at:")
    print("- http://localhost:8000/docs (Swagger UI)")
    print("- http://localhost:8000/redoc (ReDoc UI)")
    print("\nAccess the API at:")
    print("- http://localhost:8000 or http://127.0.0.1:8000")
    print("\nPress CTRL+C to quit")
    print("=====================================\n")
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )

if __name__ == "__main__":
    main()

# Run the API with Uvicorn if this file is executed directly
if __name__ == "__main__":
    print("\n=== Book Recommendation API Server ===")
    print("API Documentation available at:")
    print("- http://localhost:8000/docs (Swagger UI)")
    print("- http://localhost:8000/redoc (ReDoc UI)")
    print("\nAccess the API at:")
    print("- http://localhost:8000 or http://127.0.0.1:8000")
    print("\nPress CTRL+C to quit")
    print("=====================================\n")
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
