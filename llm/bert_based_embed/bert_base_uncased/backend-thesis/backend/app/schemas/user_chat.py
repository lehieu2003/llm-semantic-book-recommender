from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field, validator
from app.models.user_chat import ConversationRole


class UserConnectionBase(BaseModel):
    connected_user_id: UUID


class UserConnectionCreate(UserConnectionBase):
    pass


class UserConnectionUpdate(BaseModel):
    status: str = Field(..., pattern="^(accepted|rejected)$")
    
    @validator('status')
    def validate_status(cls, v):
        if v not in ['accepted', 'rejected']:
            raise ValueError('Status must be "accepted" or "rejected"')
        return v


class UserConnection(UserConnectionBase):
    id: UUID
    user_id: UUID
    status: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ChatConversationBase(BaseModel):
    name: Optional[str] = None
    is_group: bool = False
    description: Optional[str] = None
    avatar_url: Optional[str] = None


class ChatConversationCreate(ChatConversationBase):
    member_ids: List[UUID]


class ChatConversationUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    avatar_url: Optional[str] = None


class ChatConversation(ChatConversationBase):
    id: UUID
    created_by: Optional[UUID]
    created_at: datetime
    updated_at: Optional[datetime] = None
    members: List["ConversationMember"] = []

    class Config:
        from_attributes = True


class ConversationMemberBase(BaseModel):
    user_id: UUID
    role: ConversationRole = ConversationRole.MEMBER


class ConversationMemberCreate(ConversationMemberBase):
    pass


class ConversationMemberUpdate(BaseModel):
    role: Optional[ConversationRole] = None
    last_read_at: Optional[datetime] = None


class ConversationMember(ConversationMemberBase):
    id: UUID
    conversation_id: UUID
    joined_at: datetime
    last_read_at: Optional[datetime] = None
    user: Optional["User"] = None  # Will be populated from user.py schema

    class Config:
        from_attributes = True


class ChatMessageBase(BaseModel):
    content: str


class ChatMessageCreate(ChatMessageBase):
    book_id: Optional[str] = None  # Optional book sharing
    book_comment: Optional[str] = None  # Comment on shared book


class ChatMessageUpdate(BaseModel):
    content: Optional[str] = None
    is_edited: bool = True


class ChatMessage(ChatMessageBase):
    id: UUID
    conversation_id: UUID
    sender_id: UUID
    created_at: datetime
    updated_at: Optional[datetime] = None
    is_edited: bool = False
    is_deleted: bool = False
    sender: Optional["User"] = None  # Will be populated from user.py schema
    book_shares: List["BookShare"] = []  # Will be populated from book.py schema

    class Config:
        from_attributes = True


class BookShareBase(BaseModel):
    book_id: str  # Changed from UUID to str to match ISBN13
    comment: Optional[str] = None


class BookShareCreate(BookShareBase):
    message_id: UUID


class BookShare(BookShareBase):
    id: UUID
    message_id: UUID
    created_at: datetime
    book: Optional["Book"] = None  # Will be populated from book.py schema

    class Config:
        from_attributes = True


# Circular imports for forward refs
from .user import User
from .book import Book

ChatConversation.update_forward_refs()
ConversationMember.update_forward_refs()
ChatMessage.update_forward_refs()
BookShare.update_forward_refs()