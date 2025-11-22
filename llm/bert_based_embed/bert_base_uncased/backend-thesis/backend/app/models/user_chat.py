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



