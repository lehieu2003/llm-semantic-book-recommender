from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
from sqlalchemy import or_, and_, func, desc
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.user_chat import (
    UserConnection, 
    ChatConversation, 
    ConversationMember, 
    ChatMessage,
    BookShare,
    ConversationRole
)
from app.schemas import user_chat as schemas



# User Connections (Friends) Services
def create_connection_request(db: Session, user_id: UUID, target_user_id: UUID) -> UserConnection:
    """Create a new connection request between users"""
    # Check if connection already exists
    existing = db.query(UserConnection).filter(
        or_(
            and_(UserConnection.user_id == user_id, UserConnection.connected_user_id == target_user_id),
            and_(UserConnection.user_id == target_user_id, UserConnection.connected_user_id == user_id)
        )
    ).first()
    
    if existing:
        # If rejected or blocked, allow new request
        if existing.status in ["rejected", "blocked"]:
            existing.status = "pending"
            existing.user_id = user_id  # Reset initiator
            existing.connected_user_id = target_user_id
            db.commit()
            return existing
        return existing
        
    # Create new connection
    connection = UserConnection(
        user_id=user_id,
        connected_user_id=target_user_id,
        status="pending"
    )
    db.add(connection)
    db.commit()
    db.refresh(connection)
    return connection


def update_connection_status(db: Session, connection_id: UUID, status: str) -> UserConnection:
    """Update a connection request status"""
    connection = db.query(UserConnection).filter(UserConnection.id == connection_id).first()
    if connection:
        connection.status = status
        db.commit()
        db.refresh(connection)
    return connection


def get_user_connections(db: Session, user_id: UUID, status: Optional[str] = None) -> List[UserConnection]:
    """Get all connections for a user"""
    query = db.query(UserConnection).filter(
        or_(
            UserConnection.user_id == user_id,
            UserConnection.connected_user_id == user_id
        )
    )
    
    if status:
        query = query.filter(UserConnection.status == status)
    
    return query.all()


def get_connection_between_users(db: Session, user_id: UUID, other_user_id: UUID) -> Optional[UserConnection]:
    """Get connection between two users if exists"""
    return db.query(UserConnection).filter(
        or_(
            and_(UserConnection.user_id == user_id, UserConnection.connected_user_id == other_user_id),
            and_(UserConnection.user_id == other_user_id, UserConnection.connected_user_id == user_id)
        )
    ).first()


# Chat Conversations Services
def create_conversation(db: Session, user_id: UUID, conversation_data: schemas.ChatConversationCreate) -> ChatConversation:
    """Create a new conversation"""
    # Create conversation
    conversation = ChatConversation(
        name=conversation_data.name,
        is_group=conversation_data.is_group,
        created_by=user_id,
        description=conversation_data.description,
        avatar_url=conversation_data.avatar_url
    )
    db.add(conversation)
    db.flush()
    
    # Add creator as admin
    creator_member = ConversationMember(
        conversation_id=conversation.id,
        user_id=user_id,
        role=ConversationRole.ADMIN
    )
    db.add(creator_member)
    
    # Add other members
    for member_id in conversation_data.member_ids:
        if member_id != user_id:  # Skip creator as they're already added
            member = ConversationMember(
                conversation_id=conversation.id,
                user_id=member_id,
                role=ConversationRole.MEMBER
            )
            db.add(member)
    
    db.commit()
    db.refresh(conversation)
    return conversation


def get_conversation_by_id(db: Session, conversation_id: UUID) -> Optional[ChatConversation]:
    """Get a conversation by ID with members"""
    return db.query(ChatConversation).filter(
        ChatConversation.id == conversation_id
    ).options(
        joinedload(ChatConversation.members).joinedload(ConversationMember.user)
    ).first()


def get_direct_conversation(db: Session, user_id: UUID, other_user_id: UUID) -> Optional[ChatConversation]:
    """Get or create a direct (1:1) conversation between two users"""
    # Find conversations where both users are members
    user_convs = db.query(ConversationMember.conversation_id).filter(
        ConversationMember.user_id == user_id
    ).subquery()
    
    other_convs = db.query(ConversationMember.conversation_id).filter(
        ConversationMember.user_id == other_user_id
    ).subquery()
    
    # Find a direct conversation between them
    conversation = db.query(ChatConversation).filter(
        ChatConversation.id.in_(user_convs),
        ChatConversation.id.in_(other_convs),
        ChatConversation.is_group == False
    ).first()
    
    if conversation:
        return conversation
    
    # If no conversation exists, create one
    conversation_data = schemas.ChatConversationCreate(
        name=None,
        is_group=False,
        member_ids=[user_id, other_user_id]
    )
    return create_conversation(db, user_id, conversation_data)


def get_user_conversations(db: Session, user_id: UUID) -> List[Dict[str, Any]]:
    """Get all conversations for a user with latest message"""
    # Get all conversations where user is a member
    member_convs = db.query(
        ConversationMember.conversation_id
    ).filter(
        ConversationMember.user_id == user_id
    ).subquery()
    
    # Get conversations with members
    conversations = db.query(
        ChatConversation
    ).filter(
        ChatConversation.id.in_(member_convs)
    ).options(
        joinedload(ChatConversation.members).joinedload(ConversationMember.user)
    ).all()
    
    result = []
    for conv in conversations:
        # Get latest message
        latest_message = db.query(
            ChatMessage
        ).filter(
            ChatMessage.conversation_id == conv.id,
            ChatMessage.is_deleted == False
        ).order_by(
            desc(ChatMessage.created_at)
        ).first()
        
        # Get unread count
        member = next((m for m in conv.members if m.user_id == user_id), None)
        unread_count = 0
        if member and member.last_read_at:
            unread_count = db.query(ChatMessage).filter(
                ChatMessage.conversation_id == conv.id,
                ChatMessage.created_at > member.last_read_at,
                ChatMessage.sender_id != user_id,
                ChatMessage.is_deleted == False
            ).count()
        
        # Format response
        conv_dict = {
            "conversation": conv,
            "latest_message": latest_message,
            "unread_count": unread_count
        }
        result.append(conv_dict)
    
    # Sort by latest message
    result.sort(key=lambda x: x["latest_message"].created_at if x["latest_message"] else None, reverse=True)
    return result


def update_conversation(db: Session, conversation_id: UUID, update_data: schemas.ChatConversationUpdate) -> Optional[ChatConversation]:
    """Update a conversation"""
    conversation = db.query(ChatConversation).filter(ChatConversation.id == conversation_id).first()
    if not conversation:
        return None
    
    # Update fields
    if update_data.name is not None:
        conversation.name = update_data.name
    if update_data.description is not None:
        conversation.description = update_data.description
    if update_data.avatar_url is not None:
        conversation.avatar_url = update_data.avatar_url
    
    db.commit()
    db.refresh(conversation)
    return conversation


def add_conversation_member(db: Session, conversation_id: UUID, member_data: schemas.ConversationMemberCreate) -> Optional[ConversationMember]:
    """Add a member to a conversation"""
    # Check if user is already a member
    existing = db.query(ConversationMember).filter(
        ConversationMember.conversation_id == conversation_id,
        ConversationMember.user_id == member_data.user_id
    ).first()
    
    if existing:
        return existing
    
    # Add new member
    member = ConversationMember(
        conversation_id=conversation_id,
        user_id=member_data.user_id,
        role=member_data.role
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


def remove_conversation_member(db: Session, conversation_id: UUID, user_id: UUID) -> bool:
    """Remove a member from a conversation"""
    member = db.query(ConversationMember).filter(
        ConversationMember.conversation_id == conversation_id,
        ConversationMember.user_id == user_id
    ).first()
    
    if not member:
        return False
    
    db.delete(member)
    db.commit()
    return True


def update_member_role(db: Session, conversation_id: UUID, user_id: UUID, role: ConversationRole) -> Optional[ConversationMember]:
    """Update a member's role in a conversation"""
    member = db.query(ConversationMember).filter(
        ConversationMember.conversation_id == conversation_id,
        ConversationMember.user_id == user_id
    ).first()
    
    if not member:
        return None
    
    member.role = role
    db.commit()
    db.refresh(member)
    return member


def mark_conversation_as_read(db: Session, conversation_id: UUID, user_id: UUID) -> bool:
    """Mark all messages in a conversation as read by updating last_read_at"""
    member = db.query(ConversationMember).filter(
        ConversationMember.conversation_id == conversation_id,
        ConversationMember.user_id == user_id
    ).first()
    
    if not member:
        return False
    
    member.last_read_at = func.now()
    db.commit()
    return True


# Chat Messages Services
def create_message(db: Session, user_id: UUID, conversation_id: UUID, message_data: schemas.ChatMessageCreate) -> Optional[Tuple[ChatMessage, Optional[BookShare]]]:
    """Create a new message in a conversation"""
    # Check if user is member of conversation
    member = db.query(ConversationMember).filter(
        ConversationMember.conversation_id == conversation_id,
        ConversationMember.user_id == user_id
    ).first()
    
    if not member:
        return None, None
    
    # Create message
    message = ChatMessage(
        conversation_id=conversation_id,
        sender_id=user_id,
        content=message_data.content
    )
    db.add(message)
    db.flush()
    
    # Handle book sharing if applicable
    book_share = None
    if message_data.book_id:
        book_share = BookShare(
            message_id=message.id,
            book_id=message_data.book_id,
            comment=message_data.book_comment
        )
        db.add(book_share)
    
    # Mark conversation as read for sender
    member.last_read_at = func.now()
    
    db.commit()
    db.refresh(message)
    if book_share:
        db.refresh(book_share)
    
    return message, book_share


def get_conversation_messages(
    db: Session, 
    conversation_id: UUID, 
    limit: int = 50, 
    before_id: Optional[UUID] = None
) -> List[ChatMessage]:
    """Get messages in a conversation with pagination"""
    query = db.query(ChatMessage).filter(
        ChatMessage.conversation_id == conversation_id,
        ChatMessage.is_deleted == False
    ).options(
        joinedload(ChatMessage.sender),
        joinedload(ChatMessage.shared_book).joinedload(BookShare.book)
    )
    
    if before_id:
        before_msg = db.query(ChatMessage).filter(ChatMessage.id == before_id).first()
        if before_msg:
            query = query.filter(ChatMessage.created_at < before_msg.created_at)
    
    return query.order_by(desc(ChatMessage.created_at)).limit(limit).all()


def update_message(
    db: Session, 
    message_id: UUID, 
    user_id: UUID, 
    update_data: schemas.ChatMessageUpdate
) -> Optional[ChatMessage]:
    """Update a message"""
    message = db.query(ChatMessage).filter(
        ChatMessage.id == message_id,
        ChatMessage.sender_id == user_id,  # Only sender can update
        ChatMessage.is_deleted == False
    ).first()
    
    if not message:
        return None
    
    if update_data.content is not None:
        message.content = update_data.content
        message.is_edited = update_data.is_edited
    
    db.commit()
    db.refresh(message)
    return message


def delete_message(db: Session, message_id: UUID, user_id: UUID) -> bool:
    """Soft delete a message"""
    message = db.query(ChatMessage).filter(
        ChatMessage.id == message_id,
        ChatMessage.sender_id == user_id,  # Only sender can delete
        ChatMessage.is_deleted == False
    ).first()
    
    if not message:
        return False
    
    message.is_deleted = True
    db.commit()
    return True


# End of chat services