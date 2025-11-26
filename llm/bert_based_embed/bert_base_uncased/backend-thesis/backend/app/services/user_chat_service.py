from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID
from sqlalchemy import or_, and_, func, desc
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.entity import (
    User,
    UserConnection, 
    ChatConversation, 
    ConversationMember, 
    ChatMessage,
    BookShare,
    Book,
    ConversationRole
)
from app.schemas import user_chat as schemas


# User Search and Discovery Services
def search_users(
    db: Session, 
    current_user_id: UUID,
    query: Optional[str] = None, 
    limit: int = 20,
    offset: int = 0
) -> List[Dict[str, Any]]:
    """
    Search for users by username, email, or full name.
    Excludes the current user from results.
    Also includes connection status with each user.
    """
    # Build base query
    search_query = db.query(User).filter(
        User.user_id != current_user_id,  # Exclude current user
        User.is_active == True  # Only active users
    )
    
    # Apply search filter if provided
    if query and query.strip():
        search_pattern = f"%{query.strip()}%"
        search_query = search_query.filter(
            or_(
                User.username.ilike(search_pattern),
                User.email.ilike(search_pattern),
                User.full_name.ilike(search_pattern)
            )
        )
    
    # Apply pagination
    users = search_query.offset(offset).limit(limit).all()
    
    # For each user, get connection status
    result = []
    for user in users:
        # Check connection status
        connection = db.query(UserConnection).filter(
            or_(
                and_(UserConnection.user_id == current_user_id, UserConnection.connected_user_id == user.user_id),
                and_(UserConnection.user_id == user.user_id, UserConnection.connected_user_id == current_user_id)
            )
        ).first()
        
        user_dict = {
            "id": str(user.user_id),
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "avatar_url": user.avatar_url,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "connection_status": connection.status if connection else None,
            "connection_id": str(connection.id) if connection else None,
            # Determine if current user is the one who sent the request
            "is_request_sender": connection.user_id == current_user_id if connection else None
        }
        result.append(user_dict)
    
    return result


def get_user_by_id(db: Session, user_id: UUID) -> Optional[Dict[str, Any]]:
    """Get user details by ID"""
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        return None
    
    return {
        "id": str(user.user_id),
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "avatar_url": user.avatar_url,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login": user.last_login.isoformat() if user.last_login else None,
    }


def get_suggested_users(db: Session, current_user_id: UUID, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Get suggested users to connect with.
    Returns users who are not yet connected with the current user.
    """
    # Get all user IDs that current user is already connected with
    connected_user_ids = db.query(UserConnection.connected_user_id).filter(
        UserConnection.user_id == current_user_id
    ).union(
        db.query(UserConnection.user_id).filter(
            UserConnection.connected_user_id == current_user_id
        )
    ).subquery()
    
    # Find users not in connections and not the current user
    suggested_users = db.query(User).filter(
        User.user_id != current_user_id,
        User.is_active == True,
        ~User.user_id.in_(connected_user_ids)
    ).limit(limit).all()
    
    result = []
    for user in suggested_users:
        user_dict = {
            "id": str(user.user_id),
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "avatar_url": user.avatar_url,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        }
        result.append(user_dict)
    
    return result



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
        # If rejected, allow new request
        if existing.status == "rejected":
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


def update_connection_status(db: Session, connection_id: UUID, status: str, current_user_id: UUID) -> UserConnection:
    """Update a connection request status - only target user can accept/reject"""
    connection = db.query(UserConnection).filter(UserConnection.id == connection_id).first()
    if not connection:
        raise ValueError("Connection not found")
    
    # Only the target user (connected_user_id) can accept or reject the request
    if connection.connected_user_id != current_user_id:
        raise ValueError("Only the target user can accept or reject the connection request")
    
    # Validate status values - remove blocked
    if status not in ["accepted", "rejected"]:
        raise ValueError("Status must be 'accepted' or 'rejected'")
    
    connection.status = status
    db.commit()
    db.refresh(connection)
    return connection


def get_user_connections(db: Session, user_id: UUID, status: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Get connections for a user with different logic based on status:
    - status='pending': Show pending friend requests where current user is the target (received requests)
    - status='accepted': Show accepted connections (friends)
    - status=None: Show all connections
    """
    if status == "pending":
        # For pending status, only show requests where current user is the target (received requests)
        query = db.query(UserConnection).filter(
            UserConnection.connected_user_id == user_id,
            UserConnection.status == "pending"
        )
    elif status == "accepted":
        # For accepted status, show all accepted connections
        query = db.query(UserConnection).filter(
            or_(
                UserConnection.user_id == user_id,
                UserConnection.connected_user_id == user_id
            ),
            UserConnection.status == "accepted"
        )
    else:
        # Default behavior - show all connections
        query = db.query(UserConnection).filter(
            or_(
                UserConnection.user_id == user_id,
                UserConnection.connected_user_id == user_id
            )
        )
        if status:
            query = query.filter(UserConnection.status == status)
    
    connections = query.options(
        joinedload(UserConnection.user),
        joinedload(UserConnection.connected_user)
    ).all()
    
    # Enrich connections with user details
    result = []
    for conn in connections:
        # Get the user who initiated the connection
        initiator = conn.user
        # Get the user who was connected to
        target = conn.connected_user
        
        # For pending requests, show the sender info as the main "other_user"
        # For accepted connections, show the other user (not current user) as "other_user"
        if status == "pending":
            # Current user is always the target for pending requests
            other_user = initiator
            other_user_relation = "request_sender"
        else:
            # For accepted or other statuses, determine who is the "other user"
            if conn.user_id == user_id:
                other_user = target
                other_user_relation = "connected_user"
            else:
                other_user = initiator
                other_user_relation = "user"
        
        conn_dict = {
            "id": str(conn.id),
            "user_id": str(conn.user_id),
            "connected_user_id": str(conn.connected_user_id),
            "status": conn.status,
            "created_at": conn.created_at.isoformat() if conn.created_at else None,
            "updated_at": conn.updated_at.isoformat() if conn.updated_at else None,
            # Add the "other user" info
            "other_user": {
                "id": str(other_user.user_id),
                "username": other_user.username,
                "email": other_user.email,
                "full_name": other_user.full_name,
                "avatar_url": other_user.avatar_url
            } if other_user else None,
            "other_user_relation": other_user_relation,
            # Keep original fields for backward compatibility
            "user": {
                "id": str(initiator.user_id),
                "username": initiator.username,
                "email": initiator.email,
                "full_name": initiator.full_name,
                "avatar_url": initiator.avatar_url
            } if initiator else None,
            "connected_user": {
                "id": str(target.user_id),
                "username": target.username,
                "email": target.email,
                "full_name": target.full_name,
                "avatar_url": target.avatar_url
            } if target else None
        }
        result.append(conn_dict)
    
    return result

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
    from datetime import datetime, timezone
    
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
        elif not member or not member.last_read_at:
            # If user hasn't read anything yet, count all messages from others
            unread_count = db.query(ChatMessage).filter(
                ChatMessage.conversation_id == conv.id,
                ChatMessage.sender_id != user_id,
                ChatMessage.is_deleted == False
            ).count()
        
        # Convert SQLAlchemy models to dict for serialization
        conv_dict = {
            "conversation": {
                "id": str(conv.id),
                "name": conv.name,
                "is_group": conv.is_group,
                "created_by": str(conv.created_by) if conv.created_by else None,
                "description": conv.description,
                # avatar_url will be adjusted below: for direct chats use the other user's avatar,
                # for group chats return a list of member avatars (or keep conversation avatar if set).
                "avatar_url": conv.avatar_url,
                "created_at": conv.created_at.isoformat() if conv.created_at else None,
                "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
            },
            "latest_message": {
                "id": str(latest_message.id),
                "conversation_id": str(latest_message.conversation_id),
                "sender_id": str(latest_message.sender_id),
                "content": latest_message.content,
                "is_edited": latest_message.is_edited,
                "is_deleted": latest_message.is_deleted,
                "created_at": latest_message.created_at.isoformat() if latest_message.created_at else None,
                "updated_at": latest_message.updated_at.isoformat() if latest_message.updated_at else None,
            } if latest_message else None,
            "unread_count": unread_count
        }
        # Add avatar information for frontend consumption:
        try:
            if conv.is_group:
                # For groups, return list of member avatar URLs (exclude nulls)
                member_avatars = [m.user.avatar_url for m in conv.members if getattr(m, 'user', None) and m.user.avatar_url]
                # If conversation has its own avatar_url use it; also provide member avatars for preview
                conv_dict["conversation"]["member_avatars"] = member_avatars
            else:
                # Direct (1:1) chat - show the other participant's avatar and name if conversation name is empty
                other_member = next((m for m in conv.members if m.user_id != user_id), None)
                if other_member and getattr(other_member, 'user', None):
                    other_user = other_member.user
                    # If no explicit conversation avatar set, use other user's avatar
                    if not conv_dict["conversation"].get("avatar_url"):
                        conv_dict["conversation"]["avatar_url"] = other_user.avatar_url
                    # If conversation name is empty, expose other user's display name for UI
                    if not conv_dict["conversation"].get("name"):
                        conv_dict["conversation"]["name"] = other_user.full_name or other_user.username
        except Exception:
            # Avoid failing the whole response if a member/user is missing
            pass

        result.append(conv_dict)
    
    # Sort by latest message (conversations with messages first, then by created_at)
    # Use a datetime.min equivalent for conversations without messages
    result.sort(
        key=lambda x: x["latest_message"]["created_at"] if x["latest_message"] else datetime.min.replace(tzinfo=timezone.utc).isoformat(), 
        reverse=True
    )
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
            shared_by_user_id=user_id,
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
    current_user_id: UUID,
    limit: int = 50, 
    before_id: Optional[UUID] = None
) -> List[Dict[str, Any]]:
    """Get messages in a conversation with pagination and current user context"""
    query = db.query(ChatMessage).filter(
        ChatMessage.conversation_id == conversation_id,
        ChatMessage.is_deleted == False
    ).options(
        joinedload(ChatMessage.sender)
    )
    
    if before_id:
        before_msg = db.query(ChatMessage).filter(ChatMessage.id == before_id).first()
        if before_msg:
            query = query.filter(ChatMessage.created_at < before_msg.created_at)
    
    messages = query.order_by(desc(ChatMessage.created_at)).limit(limit).all()
    
    # Convert to dict with is_from_current_user field
    result = []
    for message in messages:
        # Query book shares separately for this message
        book_share = db.query(BookShare).filter(
            BookShare.message_id == message.id
        ).options(joinedload(BookShare.book)).first()
        
        book_share_info = None
        if book_share and book_share.book:
            book_share_info = {
                "book": {
                    "isbn13": book_share.book.isbn13,
                    "title": book_share.book.title,
                    "authors": book_share.book.authors,
                    "thumbnail": book_share.book.thumbnail,
                    "average_rating": book_share.book.average_rating,
                    "description": book_share.book.description,
                    "categories": book_share.book.categories,
                    "simple_categories": book_share.book.simple_categories
                },
                "comment": book_share.comment
            }
        message_dict = {
            "id": str(message.id),
            "conversation_id": str(message.conversation_id),
            "sender_id": str(message.sender_id),
            "content": message.content,
            "is_edited": message.is_edited,
            "is_deleted": message.is_deleted,
            "created_at": message.created_at.isoformat() if message.created_at else None,
            "updated_at": message.updated_at.isoformat() if message.updated_at else None,
            "is_from_current_user": message.sender_id == current_user_id,  # Key field for frontend
            "sender": {
                "id": str(message.sender.user_id),
                "username": message.sender.username,
                "email": message.sender.email,
                "full_name": message.sender.full_name,
                "avatar_url": message.sender.avatar_url,
                "role": message.sender.role if message.sender.role else None,
                "is_active": message.sender.is_active
            } if message.sender else None,
            "book_shares": book_share_info
        }
        result.append(message_dict)
    
    return result


def get_message_by_id(db: Session, message_id: UUID) -> Optional[ChatMessage]:
    """Get a message by ID with sender information"""
    return db.query(ChatMessage).filter(
        ChatMessage.id == message_id,
        ChatMessage.is_deleted == False
    ).options(
        joinedload(ChatMessage.sender)
    ).first()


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