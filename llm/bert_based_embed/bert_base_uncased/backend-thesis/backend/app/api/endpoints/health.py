from fastapi import APIRouter

router = APIRouter()

@router.get("/health")
async def health_check():
    """
    Health check endpoint to verify the API is running properly.
    """
    return {"status": "healthy"}
