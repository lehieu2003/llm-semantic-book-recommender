import sys
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), ".")))

# Import the FastAPI app from the app module
from app.main import app

# This is the entry point that Vercel uses
# No need to run uvicorn server as Vercel will handle that

# When developing locally, you can use this
if __name__ == "__main__":
    import uvicorn
    print("\n=== Book Recommendation API Server ===")
    print("API Documentation available at:")
    print("- http://localhost:8000/docs (Swagger UI)")
    print("- http://localhost:8000/redoc (ReDoc UI)")
    print("\nAccess the API at:")
    print("- http://localhost:8000 or http://127.0.0.1:8000")
    print("\nPress CTRL+C to quit")
    print("=====================================\n")
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
