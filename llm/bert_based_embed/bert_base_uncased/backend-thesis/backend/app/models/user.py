"""
User Model for SQLAlchemy
"""
from sqlalchemy import Column, String, Boolean, DateTime, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import uuid
import enum

from app.core.database import Base


# class UserRole(enum.Enum):
#     USER = "user"
#     ADMIN = "admin"


# class User(Base):
#     """User model for ORM"""
#     __tablename__ = "users"
    
#     id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, name="user_id")
#     username = Column(String(50), unique=True, nullable=False)
#     email = Column(String(255), unique=True, nullable=False)
#     password_hash = Column(String(255), nullable=False)
#     full_name = Column(String(100), nullable=True)
#     role = Column(Enum(UserRole, name='userrole', values_callable=lambda x: [e.value for e in x]), default=UserRole.USER)
#     is_active = Column(Boolean, default=True)
#     last_login = Column(DateTime(timezone=True), nullable=True)
#     created_at = Column(DateTime(timezone=True), server_default=func.now())
#     updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
#     avatar_url = Column(String(255), nullable=True)
#     provider = Column(String(50), default='local', nullable=False)
#     provider_id = Column(String(100), nullable=True)
    
#     # Relationships for user chat system
#     connections = relationship(
#         "UserConnection", 
#         foreign_keys="[UserConnection.user_id]", 
#         back_populates="user"
#     )
#     connected_by = relationship(
#         "UserConnection", 
#         foreign_keys="[UserConnection.connected_user_id]", 
#         back_populates="connected_user"
#     )
#     created_conversations = relationship(
#         "ChatConversation", 
#         back_populates="creator"
#     )
#     conversation_memberships = relationship(
#         "ConversationMember", 
#         back_populates="user"
#     )
#     sent_messages = relationship(
#         "ChatMessage", 
#         back_populates="sender"
#     )
#     book_shares = relationship(
#         "BookShare", 
#         back_populates="shared_by_user"
#     )
    
#     def __repr__(self):
#         return f"<User {self.username}>"