from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session
from starlette.status import HTTP_201_CREATED, HTTP_404_NOT_FOUND, HTTP_403_FORBIDDEN

from app.api.dependencies import get_current_user, get_db
from app.schemas import user_chat as schemas
from app.services import user_chat_service
from app.core.security import validate_token
from app.services.user_chat_service import get_user_connections as get_user_connections_service
from app.services.supabase_realtime_service import supabase_realtime
from app.models.user_chat import ConversationRole

router = APIRouter()

# WebSocket connection manager
# class ConnectionManager:
#     def __init__(self):
#         self.active_connections: Dict[UUID, Dict[UUID, WebSocket]] = {}
    
#     async def connect(self, websocket: WebSocket, user_id: UUID, conversation_id: UUID):
#         await websocket.accept()
#         if conversation_id not in self.active_connections:
#             self.active_connections[conversation_id] = {}
#         self.active_connections[conversation_id][user_id] = websocket
    
#     def disconnect(self, user_id: UUID, conversation_id: UUID):
#         if conversation_id in self.active_connections and user_id in self.active_connections[conversation_id]:
#             del self.active_connections[conversation_id][user_id]
#             if not self.active_connections[conversation_id]:
#                 del self.active_connections[conversation_id]
    
#     async def send_personal_message(self, message: Dict[str, Any], user_id: UUID, conversation_id: UUID):
#         if conversation_id in self.active_connections and user_id in self.active_connections[conversation_id]:
#             await self.active_connections[conversation_id][user_id].send_json(message)
    
#     async def broadcast_to_conversation(self, message: Dict[str, Any], conversation_id: UUID, exclude_user_id: Optional[UUID] = None):
#         if conversation_id in self.active_connections:
#             for user_id, connection in self.active_connections[conversation_id].items():
#                 if exclude_user_id is None or user_id != exclude_user_id:
#                     await connection.send_json(message)


# manager = ConnectionManager()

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
            current_user_id=current_user["user_id"],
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
            current_user_id=current_user["user_id"],
            limit=limit
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get suggested users: {str(e)}")


@router.get("/users/{user_id}", response_model=Dict[str, Any])
async def get_user_details(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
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
            user_id=current_user["user_id"], 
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
    Update a connection status (accept, reject, block).
    
    Only the target user can accept or reject a connection request.
    Either user can block the connection.
    """
    try:
        connection = user_chat_service.update_connection_status(db, connection_id, update_data.status)
        if not connection:
            raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="Connection not found")
        return connection
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update connection: {str(e)}")


@router.get("/connections", response_model=List[Dict[str, Any]])
async def get_connections(
    status: Optional[str] = Query(None, description="Filter connections by status: pending, accepted, rejected, blocked"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get all connections for the current user.
    
    Optionally filter by status: pending, accepted, rejected, blocked.
    Returns connection details with user information (name, email, avatar) for both users.
    """
    try:
        return user_chat_service.get_user_connections(db, current_user["user_id"], status)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve connections: {str(e)}")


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
        return user_chat_service.get_connection_between_users(db, current_user["user_id"], user_id)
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
        return user_chat_service.create_conversation(db, current_user["user_id"], conversation_data)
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
        return user_chat_service.get_direct_conversation(db, current_user["user_id"], user_id)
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
        return user_chat_service.get_user_conversations(db, current_user["user_id"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve conversations: {str(e)}")


@router.put("/conversations/{conversation_id}", response_model=schemas.ChatConversation)
async def update_conversation(
    conversation_id: UUID,
    update_data: schemas.ChatConversationUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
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
    current_user: dict = Depends(get_current_user)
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
        success = user_chat_service.mark_conversation_as_read(db, conversation_id, current_user["user_id"])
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
        message, book_share = user_chat_service.create_message(db, current_user["user_id"], conversation_id, message_data)
        if not message:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Conversation not found or user is not a member"
            )
        
        # Also send via Supabase Realtime for real-time updates
        try:
            await supabase_realtime.send_message(
                conversation_id=conversation_id,
                user_id=current_user["user_id"],
                content=message_data.content,
                book_id=message_data.book_id,
                book_comment=message_data.book_comment
            )
        except Exception as realtime_error:
            # Log but don't fail the request if realtime fails
            print(f"Realtime message send failed: {realtime_error}")
        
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
        return user_chat_service.get_conversation_messages(db, conversation_id, current_user["user_id"], limit, before_id)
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
        message = user_chat_service.update_message(db, message_id, current_user["user_id"], update_data)
        if not message:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Message not found or you don't have permission to update it"
            )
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
        success = user_chat_service.delete_message(db, message_id, current_user["user_id"])
        if not success:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Message not found or you don't have permission to delete it"
            )
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to delete message: {str(e)}"
        )

# WebSocket endpoint for real-time chat
# @router.websocket("/ws/{conversation_id}")
# async def websocket_endpoint(
#     websocket: WebSocket,
#     conversation_id: UUID,
#     token: str = Query(..., description="User authentication token"),
#     db: Session = Depends(get_db)
# ):
#     """
#     WebSocket endpoint for real-time chat.
    
#     Provides real-time messaging capabilities for conversation participants.
#     Requires a valid authentication token.
#     """
#     try:
#         # Validate token
#         payload = validate_token(token)
#         if not payload:
#             await websocket.close(code=4000)  # Invalid token
#             return
        
#         user_id = payload.get("user_id")
#         if not user_id:
#             await websocket.close(code=4001)  # User ID missing from token
#             return
        
#         # Connect to WebSocket
#         await manager.connect(websocket, user_id, conversation_id)
        
#         # Subscribe to Supabase Realtime for this conversation
#         async def realtime_callback(message_data):
#             """Forward realtime messages to WebSocket"""
#             try:
#                 await websocket.send_json({
#                     "type": "new_message",
#                     "data": message_data
#                 })
#             except Exception as e:
#                 print(f"Failed to send realtime message to WebSocket: {e}")
        
#         await supabase_realtime.subscribe_to_conversation(conversation_id, realtime_callback)
        
#         try:
#             # Wait for messages from client
#             while True:
#                 data = await websocket.receive_text()
#                 # Echo back or process as needed
#                 await websocket.send_json({
#                     "type": "echo",
#                     "message": f"Received: {data}"
#                 })
#         except WebSocketDisconnect:
#             # Cleanup: unsubscribe from realtime and disconnect WebSocket
#             await supabase_realtime.unsubscribe_from_conversation(conversation_id, realtime_callback)
#             manager.disconnect(user_id, conversation_id)
#     except Exception as e:
#         # Handle any errors
#         try:
#             await websocket.close(code=4003, reason=str(e)[:123])  # Limited reason length
#         except:
#             pass
    
#     try:
#         while True:
#             data = await websocket.receive_json()
            
#             # Process message
#             message_data = schemas.ChatMessageCreate(
#                 content=data.get("content", ""),
#                 book_id=data.get("book_id"),
#                 book_comment=data.get("book_comment")
#             )
            
#             # Save message to database
#             message, book_share = user_chat_service.create_message(db, user_id, conversation_id, message_data)
            
#             if message:
#                 # Format message data
#                 message_data = {
#                     "id": str(message.id),
#                     "sender_id": str(message.sender_id),
#                     "content": message.content,
#                     "created_at": message.created_at.isoformat(),
#                     "is_edited": message.is_edited,
#                     "shared_book": book_share.book if book_share else None
#                 }
                
#                 # Broadcast message to all users in conversation
#                 await manager.broadcast_to_conversation(
#                     {"type": "message", "data": message_data}, 
#                     conversation_id
#                 )
#     except WebSocketDisconnect:
#         # Handle disconnection
#         manager.disconnect(user_id, conversation_id)
#     except Exception as e:
#         # Handle other exceptions
#         print(f"WebSocket error: {e}")
#         manager.disconnect(user_id, conversation_id)


@router.post("/conversations/{conversation_id}/messages/realtime")
async def send_realtime_message(
    conversation_id: UUID,
    message_data: schemas.ChatMessageCreate,
    current_user: dict = Depends(get_current_user)
):
    """
    Send a message via Supabase Realtime only (for testing).
    
    This endpoint sends messages directly through Supabase Realtime
    without saving to the local database. Useful for testing realtime functionality.
    """
    try:
        result = await supabase_realtime.send_message(
            conversation_id=conversation_id,
            user_id=current_user["user_id"],
            content=message_data.content,
            book_id=message_data.book_id,
            book_comment=message_data.book_comment
        )
        
        if result:
            return {"success": True, "message": "Message sent via realtime", "data": result}
        else:
            raise HTTPException(status_code=500, detail="Failed to send realtime message")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Realtime error: {str(e)}")


@router.get("/realtime/test")
async def test_realtime_connection():
    """Test Supabase Realtime connection"""
    try:
        if supabase_realtime.supabase:
            return {"status": "connected", "message": "Supabase Realtime is ready"}
        else:
            return {"status": "disconnected", "message": "Supabase Realtime not initialized"}
    except Exception as e:
        return {"status": "error", "message": str(e)}