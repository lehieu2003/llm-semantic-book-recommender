from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from starlette.status import HTTP_201_CREATED, HTTP_404_NOT_FOUND, HTTP_403_FORBIDDEN
from app.api.dependencies import get_current_user, get_db
from app.schemas import user_chat as schemas
from app.services import user_chat_service
from app.services.supabase_realtime_service import supabase_realtime
from app.models.user_chat import ConversationRole

router = APIRouter()

def ensure_uuid(value):
    """Helper function to ensure a value is a UUID object"""
    if isinstance(value, UUID):
        return value
    elif isinstance(value, str):
        return UUID(value)
    else:
        raise ValueError(f"Cannot convert {type(value)} to UUID")

router = APIRouter()

# User Discovery Endpoints
@router.get("/users/search", response_model=List[Dict[str, Any]])
async def search_users(
    query: Optional[str] = Query(None, description="Search query for username, email, or full name"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Search for users to connect with.
    
    Search by username, email, or full name. Results include connection status.
    Excludes the current user from results.
    """
    try:
        return user_chat_service.search_users(
            db=db,
            current_user_id=ensure_uuid(current_user["user_id"]),
            query=query,
            limit=limit,
            offset=offset
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to search users: {str(e)}")


@router.get("/users/suggested", response_model=List[Dict[str, Any]])
async def get_suggested_users(
    limit: int = Query(10, ge=1, le=50, description="Maximum number of suggestions"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get suggested users to connect with.
    
    Returns users who are not yet connected with the current user.
    """
    try:
        return user_chat_service.get_suggested_users(
            db=db,
            current_user_id=ensure_uuid(current_user["user_id"]),
            limit=limit
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get suggested users: {str(e)}")


@router.get("/users/{user_id}", response_model=Dict[str, Any])
async def get_user_details(
    user_id: UUID,
    db: Session = Depends(get_db),
):
    """
    Get details of a specific user by ID.
    
    Returns public profile information.
    
    Args:
        user_id: Valid UUID of the user to retrieve
    
    Raises:
        422: If user_id is not a valid UUID
        404: If user not found
    """
    try:
        user = user_chat_service.get_user_by_id(db, user_id)
        if not user:
            raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="User not found")
        return user
    except HTTPException as e:
        raise e
    except ValueError as e:
        raise HTTPException(status_code=422, detail=f"Invalid user_id format: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get user details: {str(e)}")


# User Connections (Friends) Endpoints
@router.post("/connections", response_model=schemas.UserConnection, status_code=HTTP_201_CREATED)
async def create_connection(
    connection: schemas.UserConnectionCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Create a new connection request between users.
    
    A pending connection request will be sent to the target user.
    """
    try:
        result = user_chat_service.create_connection_request(
            db=db, 
            user_id=ensure_uuid(current_user["user_id"]), 
            target_user_id=connection.connected_user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create connection: {str(e)}")


@router.put("/connections/{connection_id}", response_model=schemas.UserConnection)
async def update_connection(
    connection_id: UUID,
    update_data: schemas.UserConnectionUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Update a connection status (accept, reject).
    
    Only the target user (the one who received the request) can accept or reject.
    You can check if you have permission by looking at the 'can_accept_reject' field in GET /connections response.
    """
    try:
        connection = user_chat_service.update_connection_status(
            db, 
            connection_id, 
            update_data.status, 
            ensure_uuid(current_user["user_id"])
        )
        if not connection:
            raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Connection not found")
        return connection
    except ValueError as e:
        # Provide more detailed error message
        error_msg = str(e)
        if "Only the target user" in error_msg:
            error_msg = "You can only accept/reject connection requests sent TO you (where you are the target), not requests you sent to others."
        raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail=error_msg)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update connection: {str(e)}")


@router.get("/connections", response_model=List[Dict[str, Any]])
async def get_connections(
    status: Optional[str] = Query(None, description="Filter connections: 'pending' for received friend requests, 'accepted' for confirmed friends"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get connections for the current user.
    
    Status options:
    - 'pending': Returns friend requests that current user RECEIVED (where current_user is the TARGET, waiting for your response)
      * Only these requests can be accepted/rejected by you
      * Response includes 'can_accept_reject': true field
      * Response includes 'is_current_user_target': true field
    - 'accepted': Returns confirmed friends (accepted connections)
    - None: Returns all connections regardless of status
    
    For 'pending' requests, the response includes:
    - other_user: Information about the person who sent you the request
    - can_accept_reject: Boolean indicating if you can accept/reject this request
    - is_current_user_target: Boolean indicating if you are the target (receiver) 
    - is_current_user_sender: Boolean indicating if you are the sender
    
    NOTE: Requests you SENT to others (where you are the sender) are NOT included in pending status.
    To see requests you sent, use status=None or check the search_users endpoint.
    """
    try:
        # Validate status parameter
        if status and status not in ['pending', 'accepted']:
            raise HTTPException(
                status_code=400, 
                detail="Status must be 'pending' or 'accepted'"
            )
        
        result = user_chat_service.get_user_connections(
            db, 
            ensure_uuid(current_user["user_id"]), 
            status
        )
        
        # Debug logging
        print(f"[DEBUG] get_connections endpoint: status={status}, current_user={current_user['user_id']}, result_count={len(result)}")
        for conn in result:
            print(f"[DEBUG] Connection response: id={conn['id']}, can_accept_reject={conn.get('can_accept_reject')}, is_current_user_target={conn.get('is_current_user_target')}")
        
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get connections: {str(e)}")


@router.get("/connections/sent", response_model=List[Dict[str, Any]])
async def get_sent_connection_requests(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get connection requests that current user has SENT to others.
    
    Returns pending requests where current_user is the SENDER (not the target).
    These requests are waiting for the other user to accept/reject.
    You cannot accept/reject these requests yourself.
    """
    try:
        return user_chat_service.get_user_connections(
            db, 
            ensure_uuid(current_user["user_id"]), 
            status="sent"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get sent requests: {str(e)}")

@router.get("/connections/with/{user_id}", response_model=Optional[schemas.UserConnection])
async def get_connection_with_user(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get connection between current user and specified user.
    
    Returns the connection object if it exists, otherwise returns null.
    """
    try:
        return user_chat_service.get_connection_between_users(db, ensure_uuid(current_user["user_id"]), user_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve connection: {str(e)}")


# Chat Conversations Endpoints
@router.post("/conversations", response_model=schemas.ChatConversation, status_code=HTTP_201_CREATED)
async def create_conversation(
    conversation_data: schemas.ChatConversationCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Create a new conversation (group or direct).
    
    For direct conversations, only two members should be included.
    For group conversations, at least one member besides the creator is required.
    """
    try:
        return user_chat_service.create_conversation(db, ensure_uuid(current_user["user_id"]), conversation_data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create conversation: {str(e)}")


@router.get("/conversations/{conversation_id}", response_model=schemas.ChatConversation)
async def get_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get a specific conversation by ID.
    
    Returns the conversation with its members if the user is a member.
    """
    try:
        conversation = user_chat_service.get_conversation_by_id(db, conversation_id)
        if not conversation:
            raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Conversation not found")
        return conversation
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve conversation: {str(e)}")


@router.get("/conversations/direct/{user_id}", response_model=schemas.ChatConversation)
async def get_direct_conversation(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get or create a direct (1:1) conversation with another user.
    
    If a direct conversation already exists, it will be returned.
    Otherwise, a new one will be created.
    """
    try:
        return user_chat_service.get_direct_conversation(db, ensure_uuid(current_user["user_id"]), user_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get or create direct conversation: {str(e)}")


@router.get("/conversations", response_model=List[Dict[str, Any]])
async def get_user_conversations(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get all conversations for the current user.
    
    Returns a list of conversations with the latest message and unread count.
    """
    try:
        return user_chat_service.get_user_conversations(db, ensure_uuid(current_user["user_id"]))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve conversations: {str(e)}")


@router.put("/conversations/{conversation_id}", response_model=schemas.ChatConversation)
async def update_conversation(
    conversation_id: UUID,
    update_data: schemas.ChatConversationUpdate,
    db: Session = Depends(get_db),
):
    """
    Update a conversation's details (name, description, avatar).
    
    Only members with appropriate permissions can update the conversation.
    """
    try:
        conversation = user_chat_service.update_conversation(db, conversation_id, update_data)
        if not conversation:
            raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Conversation not found")
        return conversation
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update conversation: {str(e)}")


@router.post("/conversations/{conversation_id}/members", response_model=schemas.ConversationMember, status_code=HTTP_201_CREATED)
async def add_conversation_member(
    conversation_id: UUID,
    member_data: schemas.ConversationMemberCreate,
    db: Session = Depends(get_db),
):
    """
    Add a member to a conversation.
    
    Only admins can add new members to a conversation.
    """
    try:
        member = user_chat_service.add_conversation_member(db, conversation_id, member_data)
        if not member:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Conversation not found or user is already a member"
            )
        return member
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add member to conversation: {str(e)}")


@router.delete("/conversations/{conversation_id}/members/{user_id}", status_code=204)
async def remove_conversation_member(
    conversation_id: UUID,
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Remove a member from a conversation.
    
    Admins can remove any member. Members can remove themselves.
    """
    try:
        success = user_chat_service.remove_conversation_member(db, conversation_id, user_id)
        if not success:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Member not found in conversation"
            )
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to remove member from conversation: {str(e)}")


@router.put("/conversations/{conversation_id}/members/{user_id}/role", response_model=schemas.ConversationMember)
async def update_member_role(
    conversation_id: UUID,
    user_id: UUID,
    role: ConversationRole = Query(..., description="The new role: admin, member"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Update a member's role in a conversation.
    
    Only admins can change member roles. Available roles: admin, member.
    """
    try:
        member = user_chat_service.update_member_role(db, conversation_id, user_id, role)
        if not member:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Member not found in conversation"
            )
        return member
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to update member role: {str(e)}"
        )


@router.post("/conversations/{conversation_id}/read", status_code=204)
async def mark_conversation_as_read(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Mark all messages in a conversation as read for the current user.
    
    Updates the read timestamp for the user in this conversation.
    """
    try:
        success = user_chat_service.mark_conversation_as_read(db, conversation_id, ensure_uuid(current_user["user_id"]))
        if not success:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Conversation not found or user is not a member"
            )
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to mark conversation as read: {str(e)}"
        )


# Chat Messages Endpoints
@router.post("/conversations/{conversation_id}/messages", response_model=schemas.ChatMessage, status_code=HTTP_201_CREATED)
async def create_message(
    conversation_id: UUID,
    message_data: schemas.ChatMessageCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Create a new message in a conversation.
    
    Users can only send messages to conversations they are members of.
    Optional book sharing functionality is available.
    """
    try:
        # Create message via service (saves to local database)
        message, book_share = user_chat_service.create_message(db, ensure_uuid(current_user["user_id"]), conversation_id, message_data)
        if not message:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Conversation not found or user is not a member"
            )
        
        # Reload message with sender information for response
        message = user_chat_service.get_message_by_id(db, message.id)
        
        # Broadcast via Supabase Realtime compatible format
        try:
            broadcast_payload = {
                "id": str(message.id),
                "conversation_id": str(conversation_id),
                "sender_id": str(message.sender_id),
                "content": message.content,
                "created_at": message.created_at.isoformat(),
                "is_edited": message.is_edited,
                "book_id": message_data.book_id,
                "book_comment": message_data.book_comment,
                "sender": {
                    "user_id": str(message.sender.user_id) if message.sender else None,
                    "username": message.sender.username if message.sender else None,
                    "full_name": message.sender.full_name if message.sender else None,
                    "avatar_url": message.sender.avatar_url if message.sender else None
                } if message.sender else None,
                "shared_book": {
                    "id": book_share.book_id,
                    "comment": book_share.comment
                } if book_share else None
            }
            
            # Broadcast via Supabase Realtime (for frontend compatibility)
            await supabase_realtime.broadcast_message_event(
                conversation_id=conversation_id,
                message_data=broadcast_payload
            )
        except Exception as realtime_error:
            # Log but don't fail the request if realtime fails
            print(f"Realtime broadcast failed: {realtime_error}")
        
        return message
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to create message: {str(e)}"
        )


@router.get("/conversations/{conversation_id}/messages", response_model=List[Dict[str, Any]])
async def get_conversation_messages(
    conversation_id: UUID,
    limit: int = Query(50, ge=1, le=100, description="Number of messages to retrieve"),
    before_id: Optional[UUID] = Query(None, description="Message ID to paginate before"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get messages in a conversation with pagination.
    
    Returns most recent messages first. Use before_id for pagination.
    Includes is_from_current_user field to help frontend distinguish message ownership.
    """
    try:
        return user_chat_service.get_conversation_messages(db, conversation_id, ensure_uuid(current_user["user_id"]), limit, before_id)
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to retrieve messages: {str(e)}"
        )


@router.put("/messages/{message_id}", response_model=schemas.ChatMessage)
async def update_message(
    message_id: UUID,
    update_data: schemas.ChatMessageUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Update a message's content.
    
    Users can only edit their own messages.
    """
    try:
        message = user_chat_service.update_message(db, message_id, ensure_uuid(current_user["user_id"]), update_data)
        if not message:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Message not found or you don't have permission to update it"
            )
        
        # Broadcast update via Supabase Realtime
        try:
            broadcast_payload = {
                "id": str(message.id),
                "content": message.content,
                "is_edited": message.is_edited,
                "updated_at": message.updated_at.isoformat() if message.updated_at else None
            }
            
            # Supabase Realtime broadcast
            await supabase_realtime.broadcast_message_update_event(
                conversation_id=message.conversation_id,
                update_data=broadcast_payload
            )
        except Exception as broadcast_error:
            print(f"Failed to broadcast message update: {broadcast_error}")
        
        return message
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to update message: {str(e)}"
        )


@router.delete("/messages/{message_id}", status_code=204)
async def delete_message(
    message_id: UUID,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Delete a message (soft delete).
    
    Users can only delete their own messages.
    """
    try:
        # Get message info before deletion for broadcasting
        message = user_chat_service.get_message_by_id(db, message_id)
        if not message or message.sender_id != ensure_uuid(current_user["user_id"]):
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Message not found or you don't have permission to delete it"
            )
        
        conversation_id = message.conversation_id
        success = user_chat_service.delete_message(db, message_id, ensure_uuid(current_user["user_id"]))
        if not success:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Message not found or you don't have permission to delete it"
            )
        
        # Broadcast deletion via Supabase Realtime
        try:
            broadcast_payload = {
                "id": str(message_id),
                "deleted_by": str(ensure_uuid(current_user["user_id"]))
            }
           
            # Supabase Realtime broadcast
            await supabase_realtime.broadcast_message_delete_event(
                conversation_id=conversation_id,
                delete_data=broadcast_payload
            )
        except Exception as broadcast_error:
            print(f"Failed to broadcast message deletion: {broadcast_error}")
            
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to delete message: {str(e)}"
        )

async def handle_broadcast_event(event: str, payload: Dict[str, Any], user_id: UUID, conversation_id: UUID, db: Session):
    """Handle broadcast events (new_message, update_message, delete_message)"""
    try:
        if event == "new_message":
            # Create new message
            message_data = schemas.ChatMessageCreate(
                content=payload.get("content", ""),
                book_id=payload.get("book_id"),
                book_comment=payload.get("book_comment")
            )
            
            # Save to database
            message, book_share = user_chat_service.create_message(db, user_id, conversation_id, message_data)
            
            if message:
                # Format for broadcast
                broadcast_payload = {
                    "id": str(message.id),
                    "conversation_id": str(conversation_id),
                    "sender_id": str(message.sender_id),
                    "content": message.content,
                    "created_at": message.created_at.isoformat(),
                    "is_edited": message.is_edited,
                    "book_id": message_data.book_id,
                    "book_comment": message_data.book_comment,
                    "shared_book": {
                        "id": book_share.book_id,
                        "comment": book_share.comment
                    } if book_share else None
                }
                
                
                # Broadcast via Supabase Realtime
                await supabase_realtime.broadcast_message_event(
                    conversation_id=conversation_id,
                    message_data=broadcast_payload
                )
                
        elif event == "update_message":
            # Update existing message
            message_id = UUID(payload.get("message_id"))
            update_data = schemas.ChatMessageUpdate(
                content=payload.get("content"),
                is_edited=True
            )
            
            updated_message = user_chat_service.update_message(db, message_id, user_id, update_data)
            if updated_message:
                broadcast_payload = {
                    "id": str(updated_message.id),
                    "content": updated_message.content,
                    "is_edited": updated_message.is_edited,
                    "updated_at": updated_message.updated_at.isoformat() if updated_message.updated_at else None
                }
                
                # Supabase Realtime broadcast
                await supabase_realtime.broadcast_message_update_event(
                    conversation_id=conversation_id,
                    update_data=broadcast_payload
                )
                
        elif event == "delete_message":
            # Delete message
            message_id = UUID(payload.get("message_id"))
            success = user_chat_service.delete_message(db, message_id, user_id)
            if success:
                broadcast_payload = {
                    "id": str(message_id),
                    "deleted_by": str(user_id)
                }
              
                # Supabase Realtime broadcast
                await supabase_realtime.broadcast_message_delete_event(
                    conversation_id=conversation_id,
                    delete_data=broadcast_payload
                )
                
    except Exception as e:
        print(f"Error handling broadcast event {event}: {e}")