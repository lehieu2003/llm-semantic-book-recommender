from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field, validator


class UserConnectionBase(BaseModel):
    connected_user_id: UUID


class UserConnectionCreate(UserConnectionBase):
    pass


class UserConnectionUpdate(BaseModel):
    status: str


class UserConnection(UserConnectionBase):
    id: UUID
    user_id: UUID
    status: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        orm_mode = True


class ChatConversationBase(BaseModel):
    name: Optional[str] = None
    is_group: bool = False
    description: Optional[str] = None
    avatar_url: Optional[str] = None
    is_reading_club: bool = False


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
        orm_mode = True


class ConversationMemberBase(BaseModel):
    user_id: UUID
    role: str = "member"


class ConversationMemberCreate(ConversationMemberBase):
    pass


class ConversationMemberUpdate(BaseModel):
    role: Optional[str] = None
    last_read_at: Optional[datetime] = None


class ConversationMember(ConversationMemberBase):
    id: UUID
    conversation_id: UUID
    joined_at: datetime
    last_read_at: Optional[datetime] = None
    user: Optional["User"] = None  # Will be populated from user.py schema

    class Config:
        orm_mode = True


class ChatMessageBase(BaseModel):
    content: str


class ChatMessageCreate(ChatMessageBase):
    book_id: Optional[UUID] = None  # Optional book sharing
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
    shared_book: Optional["BookShare"] = None

    class Config:
        orm_mode = True


class BookShareBase(BaseModel):
    book_id: UUID
    comment: Optional[str] = None


class BookShareCreate(BookShareBase):
    message_id: UUID


class BookShare(BookShareBase):
    id: UUID
    message_id: UUID
    created_at: datetime
    book: Optional["Book"] = None  # Will be populated from book.py schema

    class Config:
        orm_mode = True


class ReadingClubBookBase(BaseModel):
    book_id: UUID
    status: str = "current"
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class ReadingClubBookCreate(ReadingClubBookBase):
    pass


class ReadingClubBookUpdate(BaseModel):
    status: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class ReadingClubBook(ReadingClubBookBase):
    id: UUID
    club_id: UUID
    added_by: Optional[UUID]
    created_at: datetime
    book: Optional["Book"] = None  # Will be populated from book.py schema

    class Config:
        orm_mode = True


# Circular imports for forward refs
from .user import User
from .book import Book

ChatConversation.update_forward_refs()
ConversationMember.update_forward_refs()
ChatMessage.update_forward_refs()
BookShare.update_forward_refs()
ReadingClubBook.update_forward_refs()