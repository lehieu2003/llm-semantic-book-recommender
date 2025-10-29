"""
User Chat Models for SQLAlchemy
"""
from sqlalchemy import Column, ForeignKey, String, Text, Boolean, DateTime, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import uuid
import enum

from app.core.database import Base


class ConversationRole(enum.Enum):
    ADMIN = "admin"
    MEMBER = "member"


class UserConnection(Base):
    """User connections/friendships table"""
    __tablename__ = "user_connections"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    connected_user_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    status = Column(String(20), nullable=False, default="pending")  # pending, accepted, rejected, blocked
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", foreign_keys="[UserConnection.user_id]", back_populates="connections")
    connected_user = relationship("User", foreign_keys="[UserConnection.connected_user_id]", back_populates="connected_by")


class ChatConversation(Base):
    """Chat conversations table for both 1-1 and group chats"""
    __tablename__ = "chat_conversations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=True)  # Name for group chats, NULL for 1-1 chats
    is_group = Column(Boolean, default=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    # Group settings
    description = Column(Text, nullable=True)
    avatar_url = Column(String(255), nullable=True)
    
    # Relationships
    creator = relationship("User", back_populates="created_conversations")
    members = relationship("ConversationMember", back_populates="conversation")
    messages = relationship("ChatMessage", back_populates="conversation")


class ConversationMember(Base):
    """Members of a conversation"""
    __tablename__ = "conversation_members"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("chat_conversations.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    role = Column(Enum(ConversationRole, name='conversation_role', values_callable=lambda x: [e.value for e in x]), nullable=False, default=ConversationRole.MEMBER)
    joined_at = Column(DateTime(timezone=True), server_default=func.now())
    last_read_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    conversation = relationship("ChatConversation", back_populates="members")
    user = relationship("User", back_populates="conversation_memberships")


class ChatMessage(Base):
    """Messages in conversations"""
    __tablename__ = "chat_messages"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("chat_conversations.id", ondelete="CASCADE"), nullable=False)
    sender_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    is_edited = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    
    # Relationships
    conversation = relationship("ChatConversation", back_populates="messages")
    sender = relationship("User", back_populates="sent_messages")
    shared_book = relationship("BookShare", uselist=False, back_populates="message")


class BookShare(Base):
    """Book sharing in chats"""
    __tablename__ = "book_shares"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    message_id = Column(UUID(as_uuid=True), ForeignKey("chat_messages.id", ondelete="CASCADE"), nullable=False)
    shared_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    book_id = Column(String(13), ForeignKey("books.isbn13", ondelete="CASCADE"), nullable=False)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    message = relationship("ChatMessage", back_populates="shared_book")
    shared_by_user = relationship("User", back_populates="book_shares")
    book = relationship("Book", back_populates="shares")


class Book(Base):
    """Books table - existing table in database"""
    __tablename__ = "books"
    
    isbn13 = Column(String(13), primary_key=True)
    isbn10 = Column(String(10), nullable=True)
    title = Column(Text, nullable=True)
    title_and_subtitle = Column(Text, nullable=True)
    authors = Column(Text, nullable=True)
    categories = Column(Text, nullable=True)
    simple_categories = Column(String, nullable=True)
    thumbnail = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    tagged_description = Column(Text, nullable=True)
    published_year = Column(String, nullable=True)
    average_rating = Column(String, nullable=True)
    num_pages = Column(String, nullable=True)
    ratings_count = Column(String, nullable=True)
    
    # Relationships
    shares = relationship("BookShare", back_populates="book")


