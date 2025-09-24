from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime

class ChatSessionBase(BaseModel):
    """
    Base schema for chat session.
    """
    title: str

class ChatSessionCreate(ChatSessionBase):
    """
    Schema for creating a new chat session.
    """
    user_id: Optional[str] = None

class ChatSessionUpdate(ChatSessionBase):
    """
    Schema for updating a chat session.
    """
    pass

class ChatSession(ChatSessionBase):
    """
    Schema for a chat session.
    """
    session_id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

class ChatMessageBase(BaseModel):
    """
    Base schema for chat message.
    """
    role: str
    content: str

class ChatMessageCreate(ChatMessageBase):
    """
    Schema for creating a new chat message.
    """
    session_id: str
    metadata: Optional[Dict[str, Any]] = None

class ChatMessage(ChatMessageBase):
    """
    Schema for a chat message.
    """
    message_id: str
    session_id: str
    created_at: datetime
    metadata: Optional[Dict[str, Any]] = None

class ChatHistory(BaseModel):
    """
    Schema for chat history.
    """
    session: ChatSession
    messages: List[ChatMessage]

# Adding the missing classes that are imported in __init__.py
class Chat(BaseModel):
    """
    Schema for a chat interaction.
    """
    message: str
    user_id: Optional[str] = None
    session_id: Optional[str] = None

class ChatCreate(BaseModel):
    """
    Schema for creating a new chat.
    """
    message: str
    user_id: Optional[str] = None
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    """
    Schema for a response to a chat message.
    """
    response: str
    metadata: Optional[Dict[str, Any]] = None
