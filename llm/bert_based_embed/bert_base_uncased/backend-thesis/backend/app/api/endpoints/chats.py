from fastapi import APIRouter, Depends, HTTPException, Body, Path, Query
from typing import Dict

from app.services.chat_service import ChatService, get_chat_service
from app.schemas.chat import ChatSessionCreate, ChatSessionUpdate, ChatMessageCreate
from app.api.dependencies import get_current_user

router = APIRouter()

@router.post("/sessions", response_model=Dict)
async def create_chat_session(
    session_data: ChatSessionCreate,
    current_user: dict = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
):
    """
    Create a new chat session.
    """
    # Use the authenticated user's ID instead of the one from the request
    user_id = current_user.get("user_id")
    result = await chat_service.create_chat_session(
        user_id=user_id,
        title=session_data.title
    )
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/sessions", response_model=Dict)
async def get_all_chat_sessions(
    current_user: dict = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
):
    """
    Get all chat sessions for a user.
    """
    user_id = current_user.get("user_id")
    result = await chat_service.get_all_chat_sessions(user_id=user_id)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/sessions/{session_id}", response_model=Dict)
async def get_chat_history(
    session_id: str = Path(..., description="Session ID"),
    current_user: dict = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
):
    """
    Get chat history for a session.
    
    Returns complete message history including all metadata and context information
    for messages processed with RAG, matching the format of chat_with_rag responses.
    """
    user_id = current_user.get("user_id")
    result = await chat_service.get_chat_history(
        session_id=session_id,
        user_id=user_id
    )
    
    if not result["success"]:
        if result.get("error") == "Chat session not found":
            raise HTTPException(status_code=404, detail="Chat session not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.put("/sessions/{session_id}", response_model=Dict)
async def update_session_title(
    session_id: str = Path(..., description="Session ID"),
    user_id: str = Query(..., description="User ID"),
    session_data: ChatSessionUpdate = Body(...),
    chat_service: ChatService = Depends(get_chat_service)
):
    """
    Update chat session title.
    """
    result = await chat_service.update_session_title(
        session_id=session_id,
        title=session_data.title,
        user_id=user_id
    )
    
    if not result["success"]:
        if result.get("error") == "Chat session not found":
            raise HTTPException(status_code=404, detail="Chat session not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.delete("/sessions/{session_id}", response_model=Dict)
async def delete_chat_session(
    session_id: str = Path(..., description="Session ID"),
    user_id: str = Query(..., description="User ID"),
    chat_service: ChatService = Depends(get_chat_service)
):
    """
    Delete a chat session.
    """
    result = await chat_service.delete_chat_session(
        session_id=session_id,
        user_id=user_id
    )
    
    if not result["success"]:
        if result.get("error") == "Chat session not found":
            raise HTTPException(status_code=404, detail="Chat session not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.delete("/sessions/{session_id}/messages", response_model=Dict)
async def clear_chat_history(
    session_id: str = Path(..., description="Session ID"),
    user_id: str = Query(..., description="User ID"),
    chat_service: ChatService = Depends(get_chat_service)
):
    """
    Clear chat history for a session.
    """
    result = await chat_service.clear_chat_history(
        session_id=session_id,
        user_id=user_id
    )
    
    if not result["success"]:
        if result.get("error") == "Chat session not found":
            raise HTTPException(status_code=404, detail="Chat session not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.post("/messages", response_model=Dict)
async def save_chat_message(
    message_data: ChatMessageCreate,
    chat_service: ChatService = Depends(get_chat_service)
):
    """
    Save a chat message.
    """
    result = await chat_service.save_chat_message(
        session_id=message_data.session_id,
        role=message_data.role,
        content=message_data.content,
        metadata=message_data.metadata
    )
    result_bot = await chat_service.get_bot_response(
        session_id=message_data.session_id
    )
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    # Add context for consistency with chat_with_rag
    context = {}
    if result_bot.get("metadata"):
        context = {
            "books_used": result_bot["metadata"].get("context_books", []),
            "search_query": result_bot["metadata"].get("search_query"),
            "fallback_used": result_bot["metadata"].get("fallback_used", False),
            "sources": result_bot["metadata"].get("sources", []),
            "max_local_similarity": result_bot["metadata"].get("max_local_similarity", 0),
            "rag_enabled": False
        }
    
    return {
        "success": True,
        "message": result["message"],
        "bot_message": result_bot["content"],
        "context": context
    }

@router.post("/messages/rag", response_model=Dict)
async def chat_with_rag(
    session_id: str = Body(..., description="Chat session ID"),
    user_id: str = Body(..., description="User ID"),
    message: str = Body(..., description="User message"),
    use_rag: bool = Body(True, description="Enable RAG (Retrieval-Augmented Generation)"),
    chat_service: ChatService = Depends(get_chat_service)
):
    """
    Send a message and get AI response with RAG (Retrieval-Augmented Generation).
    
    This endpoint processes the user message, searches for relevant books,
    and generates a contextual response using the found information.
    """
    result = await chat_service.process_chat_message_with_rag(
        session_id=session_id,
        user_id=user_id,
        user_message=message,
        use_rag=use_rag
    )
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result
