from datetime import datetime
from uuid import UUID, uuid4
from typing import Optional, List
from sqlalchemy.orm import Mapped, mapped_column, relationship, DeclarativeBase
from sqlalchemy import (
    ForeignKey, String, Integer, Text, Float, TIMESTAMP, Boolean, 
    JSON, Enum as SQLEnum, UniqueConstraint, Index, func
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID, ARRAY, JSONB
from pgvector.sqlalchemy import Vector
from app.core.database import Base
import enum


# Enums
class BookStatus(str, enum.Enum):
    WANT_TO_READ = "want_to_read"
    READING = "reading"
    READ = "read"
    ABANDONED = "abandoned"


class ConversationRole(str, enum.Enum):
    ADMIN = "admin"
    MEMBER = "member"


class UserRole(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"


# Models
class User(Base):
    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String)
    avatar_url: Mapped[Optional[str]] = mapped_column(String)
    personal: Mapped[Optional[str]] = mapped_column(Text)
    # role: Mapped[Optional[UserRole]] = mapped_column(SQLEnum(UserRole))
    role: Mapped[Optional[str]] = mapped_column(
        String(50),    # hoặc Text()
        default="user"
    )
    provider: Mapped[Optional[str]] = mapped_column(String)
    provider_id: Mapped[Optional[str]] = mapped_column(String)
    is_active: Mapped[Optional[bool]] = mapped_column(Boolean, default=True)
    enable: Mapped[Optional[bool]] = mapped_column(Boolean, default=True)
    last_login: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True))
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    bookshelves: Mapped[List["Bookshelf"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    favorites: Mapped[List["Favorite"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    ratings: Mapped[List["Rating"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    chat_messages: Mapped[List["ChatMessage"]] = relationship(foreign_keys="ChatMessage.sender_id", back_populates="sender")
    conversations_created: Mapped[List["ChatConversation"]] = relationship(back_populates="creator")
    conversation_memberships: Mapped[List["ConversationMember"]] = relationship(back_populates="user")
    user_connections_initiated: Mapped[List["UserConnection"]] = relationship(foreign_keys="UserConnection.user_id", back_populates="user")
    user_connections_received: Mapped[List["UserConnection"]] = relationship(foreign_keys="UserConnection.connected_user_id", back_populates="connected_user")
    book_shares: Mapped[List["BookShare"]] = relationship(back_populates="shared_by_user")
    chat_sessions_rag: Mapped[List["ChatSessionRag"]] = relationship(back_populates="user")
    chat_messages_rag: Mapped[List["ChatMessageRag"]] = relationship(back_populates="user")
    password_reset: Mapped[Optional["PasswordReset"]] = relationship(back_populates="user", uselist=False)


class Book(Base):
    __tablename__ = "books"

    isbn13: Mapped[str] = mapped_column(String, primary_key=True)
    isbn10: Mapped[Optional[str]] = mapped_column(String)
    title: Mapped[Optional[str]] = mapped_column(String)
    title_and_subtitle: Mapped[Optional[str]] = mapped_column(Text)
    authors: Mapped[Optional[str]] = mapped_column(String)
    categories: Mapped[Optional[str]] = mapped_column(String)
    simple_categories: Mapped[Optional[str]] = mapped_column(String)
    thumbnail: Mapped[Optional[str]] = mapped_column(String)
    description: Mapped[Optional[str]] = mapped_column(Text)
    tagged_description: Mapped[Optional[str]] = mapped_column(Text)
    published_year: Mapped[Optional[int]] = mapped_column(Integer)
    average_rating: Mapped[Optional[float]] = mapped_column(Float)
    num_pages: Mapped[Optional[int]] = mapped_column(Integer)
    ratings_count: Mapped[Optional[int]] = mapped_column(Integer)
    
    # Emotion scores
    joy: Mapped[Optional[float]] = mapped_column(Float)
    sadness: Mapped[Optional[float]] = mapped_column(Float)
    anger: Mapped[Optional[float]] = mapped_column(Float)
    fear: Mapped[Optional[float]] = mapped_column(Float)
    surprise: Mapped[Optional[float]] = mapped_column(Float)
    disgust: Mapped[Optional[float]] = mapped_column(Float)
    neutral: Mapped[Optional[float]] = mapped_column(Float)
    
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    bookshelves: Mapped[List["Bookshelf"]] = relationship(back_populates="book", cascade="all, delete-orphan")
    favorites: Mapped[List["Favorite"]] = relationship(back_populates="book", cascade="all, delete-orphan")
    ratings: Mapped[List["Rating"]] = relationship(back_populates="book", cascade="all, delete-orphan")
    book_features: Mapped[Optional["BookFeature"]] = relationship(back_populates="book", uselist=False)
    book_embedding: Mapped[Optional["BookEmbedding"]] = relationship(back_populates="book", uselist=False)
    similarities_1: Mapped[List["ItemSimilarity"]] = relationship(foreign_keys="ItemSimilarity.isbn13_1", back_populates="book_1")
    similarities_2: Mapped[List["ItemSimilarity"]] = relationship(foreign_keys="ItemSimilarity.isbn13_2", back_populates="book_2")
    book_shares: Mapped[List["BookShare"]] = relationship("BookShare", back_populates="book")


class BookFeature(Base):
    __tablename__ = "book_features"

    isbn13: Mapped[str] = mapped_column(String, ForeignKey("books.isbn13"), primary_key=True)
    author_vector: Mapped[list] = mapped_column(ARRAY(Float), nullable=False)
    category_vector: Mapped[list] = mapped_column(ARRAY(Float), nullable=False)
    emotion_vector: Mapped[list] = mapped_column(ARRAY(Float), nullable=False)
    num_pages_norm: Mapped[Optional[float]] = mapped_column(Float)
    published_year_norm: Mapped[Optional[float]] = mapped_column(Float)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    book: Mapped["Book"] = relationship(back_populates="book_features")


class BookEmbedding(Base):
    __tablename__ = "book_embeddings"

    isbn13: Mapped[str] = mapped_column(
        String,
        ForeignKey("books.isbn13"),
        primary_key=True
    )
    embedding: Mapped[Optional[str]] = mapped_column(Vector)

    # Relationships
    book: Mapped["Book"] = relationship(back_populates="book_embedding")


class Bookshelf(Base):
    __tablename__ = "bookshelf"

    id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), nullable=False)
    isbn13: Mapped[str] = mapped_column(String, ForeignKey("books.isbn13"), nullable=False)
    status: Mapped[Optional[str]] = mapped_column(String)
    date_started: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True))
    date_finished: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True))
    added_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    user: Mapped["User"] = relationship(back_populates="bookshelves")
    book: Mapped["Book"] = relationship(back_populates="bookshelves")


class Favorite(Base):
    __tablename__ = "favorites"

    id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), nullable=False)
    isbn13: Mapped[str] = mapped_column(String, ForeignKey("books.isbn13"), nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    user: Mapped["User"] = relationship(back_populates="favorites")
    book: Mapped["Book"] = relationship(back_populates="favorites")


class Rating(Base):
    __tablename__ = "ratings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), nullable=False)
    isbn13: Mapped[str] = mapped_column(String, ForeignKey("books.isbn13"), nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False)
    rating_source: Mapped[Optional[str]] = mapped_column(String)
    weight: Mapped[Optional[float]] = mapped_column(Float)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    user: Mapped["User"] = relationship(back_populates="ratings")
    book: Mapped["Book"] = relationship(back_populates="ratings")


class ItemSimilarity(Base):
    __tablename__ = "item_similarity"
    __table_args__ = (
        UniqueConstraint('isbn13_1', 'isbn13_2', name='uq_item_similarity'),
    )

    isbn13_1: Mapped[str] = mapped_column(String, ForeignKey("books.isbn13"), primary_key=True)
    isbn13_2: Mapped[str] = mapped_column(String, ForeignKey("books.isbn13"), primary_key=True)
    similarity: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    book_1: Mapped["Book"] = relationship(foreign_keys=[isbn13_1], back_populates="similarities_1")
    book_2: Mapped["Book"] = relationship(foreign_keys=[isbn13_2], back_populates="similarities_2")


class UserSimilarity(Base):
    __tablename__ = "user_similarity"
    __table_args__ = (
        UniqueConstraint('user_id_1', 'user_id_2', name='uq_user_similarity'),
    )

    user_id_1: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), primary_key=True)
    user_id_2: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), primary_key=True)
    similarity: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())


class SimilarityMetadata(Base):
    __tablename__ = "similarity_metadata"

    type: Mapped[str] = mapped_column(String, primary_key=True)
    last_computed: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    total_pairs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())


class InteractionScore(Base):
    __tablename__ = "interaction_scores"

    id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(String, nullable=False)
    book_id: Mapped[Optional[str]] = mapped_column(String)
    score: Mapped[Optional[float]] = mapped_column(Float)
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())


class ChatConversation(Base):
    __tablename__ = "chat_conversations"

    id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[Optional[str]] = mapped_column(String)
    description: Mapped[Optional[str]] = mapped_column(Text)
    avatar_url: Mapped[Optional[str]] = mapped_column(String)
    is_group: Mapped[Optional[bool]] = mapped_column(Boolean, default=False)
    created_by: Mapped[Optional[str]] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"))
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    creator: Mapped[Optional["User"]] = relationship(back_populates="conversations_created")
    messages: Mapped[List["ChatMessage"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")
    members: Mapped[List["ConversationMember"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    conversation_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("chat_conversations.id"), nullable=False)
    sender_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_edited: Mapped[Optional[bool]] = mapped_column(Boolean, default=False)
    is_deleted: Mapped[Optional[bool]] = mapped_column(Boolean, default=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    conversation: Mapped["ChatConversation"] = relationship(back_populates="messages")
    sender: Mapped["User"] = relationship(foreign_keys=[sender_id], back_populates="chat_messages")
    book_shares: Mapped[List["BookShare"]] = relationship("BookShare", back_populates="message", cascade="all, delete-orphan")


class ConversationMember(Base):
    __tablename__ = "conversation_members"

    id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    conversation_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("chat_conversations.id"), nullable=False)
    user_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), nullable=False)
    # role: Mapped[ConversationRole] = mapped_column(SQLEnum(ConversationRole), default=ConversationRole.MEMBER)
    role: Mapped[str] = mapped_column(
        String(50),    # hoặc Text()
        default="member"
    )
    joined_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    last_read_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True))

    # Relationships
    conversation: Mapped["ChatConversation"] = relationship(back_populates="members")
    user: Mapped["User"] = relationship(back_populates="conversation_memberships")


class BookShare(Base):
    __tablename__ = "book_shares"

    id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    message_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("chat_messages.id"), nullable=False)
    book_id: Mapped[str] = mapped_column(String, ForeignKey("books.isbn13"), nullable=False)
    shared_by_user_id: Mapped[Optional[str]] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"))
    comment: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())

    # Relationships
    message: Mapped["ChatMessage"] = relationship("ChatMessage", back_populates="book_shares")
    book: Mapped["Book"] = relationship("Book", back_populates="book_shares")
    shared_by_user: Mapped[Optional["User"]] = relationship("User", back_populates="book_shares")


class UserConnection(Base):
    __tablename__ = "user_connections"

    id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), nullable=False)
    connected_user_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    user: Mapped["User"] = relationship(foreign_keys=[user_id], back_populates="user_connections_initiated")
    connected_user: Mapped["User"] = relationship(foreign_keys=[connected_user_id], back_populates="user_connections_received")


class ChatSessionRag(Base):
    __tablename__ = "chat_sessions_rag"

    session_id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[Optional[str]] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"))
    title: Mapped[str] = mapped_column(String, nullable=False, default="")
    model_type: Mapped[str] = mapped_column(String, nullable=False, default="")
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())

    # Relationships
    user: Mapped[Optional["User"]] = relationship(back_populates="chat_sessions_rag")
    messages: Mapped[List["ChatMessageRag"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class ChatMessageRag(Base):
    __tablename__ = "chat_messages_rag"

    message_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[Optional[str]] = mapped_column(String, ForeignKey("chat_sessions_rag.session_id"))
    user_id: Mapped[Optional[str]] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"))
    message_content: Mapped[str] = mapped_column(Text, nullable=False)
    message_type: Mapped[str] = mapped_column(String, nullable=False)
    search_type: Mapped[Optional[str]] = mapped_column(String)
    intent_data: Mapped[Optional[dict]] = mapped_column(JSONB)
    books_data: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())

    # Relationships
    session: Mapped[Optional["ChatSessionRag"]] = relationship(back_populates="messages")
    user: Mapped[Optional["User"]] = relationship(back_populates="chat_messages_rag")


class EventStore(Base):
    __tablename__ = "event_store"

    id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    source: Mapped[str] = mapped_column(String, nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)
    payload: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)


class PasswordReset(Base):
    __tablename__ = "password_resets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), unique=True, nullable=False)
    reset_token: Mapped[str] = mapped_column(String, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())

    # Relationships
    user: Mapped["User"] = relationship(back_populates="password_reset")


# CREATE TABLE user_similarity (
#     user_id_1 UUID NOT NULL,
#     user_id_2 UUID NOT NULL,
#     similarity_score FLOAT NOT NULL,
#     updated_at TIMESTAMP DEFAULT NOW(),
#     PRIMARY KEY (user_id_1, user_id_2),
#     CHECK (user_id_1 < user_id_2)  -- Tránh duplicate (A,B) và (B,A)
# );

# CREATE INDEX idx_user_sim_1 ON user_similarity(user_id_1, similarity_score DESC);
# CREATE INDEX idx_user_sim_2 ON user_similarity(user_id_2, similarity_score DESC);

class UserSimilarityBehavior(Base):
    __tablename__ = "user_similarity_behavior"
    __table_args__ = (
        UniqueConstraint('user_id_1', 'user_id_2', name='uq_user_similarity_behavior'),
    )
    user_id_1: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), primary_key=True)
    user_id_2: Mapped[str] = mapped_column(PGUUID(as_uuid=False), ForeignKey("users.user_id"), primary_key=True)
    similarity: Mapped[float] = mapped_column(Float, nullable=False)
    updated_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), onupdate=func.now())
    created_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())

