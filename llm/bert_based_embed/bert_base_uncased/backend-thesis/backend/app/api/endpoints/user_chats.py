from typing import List, Optional, Dict, Any
from uuid import UUID
import asyncio
import time
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session
from starlette.status import HTTP_201_CREATED, HTTP_404_NOT_FOUND, HTTP_403_FORBIDDEN

from app.api.dependencies import get_current_user, get_db
from app.schemas import user_chat as schemas
from app.services import user_chat_service
from app.core.security import validate_token
from app.services.supabase_realtime_service import supabase_realtime
from app.models.user_chat import ConversationRole

router = APIRouter()

# WebSocket connection manager compatible with Supabase Realtime format
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[UUID, Dict[UUID, WebSocket]] = {}
        self.user_presence: Dict[UUID, Dict[UUID, Dict[str, Any]]] = {}
        self.typing_users: Dict[UUID, Dict[UUID, float]] = {}
    
    async def connect(self, websocket: WebSocket, user_id: UUID, conversation_id: UUID, user_info: Dict[str, Any] = None):
        await websocket.accept()
        if conversation_id not in self.active_connections:
            self.active_connections[conversation_id] = {}
            self.user_presence[conversation_id] = {}
            self.typing_users[conversation_id] = {}
        
        self.active_connections[conversation_id][user_id] = websocket
        
        # Add user presence (compatible with Supabase presence tracking)
        self.user_presence[conversation_id][user_id] = {
            "user_id": str(user_id),
            "online_at": datetime.now().isoformat(),
            **(user_info or {})
        }
        
        # Broadcast presence join event
        await self.broadcast_presence_event(conversation_id, "join", user_id)
        
    def disconnect(self, user_id: UUID, conversation_id: UUID):
        if conversation_id in self.active_connections and user_id in self.active_connections[conversation_id]:
            del self.active_connections[conversation_id][user_id]
            
            # Remove from presence and typing
            if conversation_id in self.user_presence and user_id in self.user_presence[conversation_id]:
                del self.user_presence[conversation_id][user_id]
            if conversation_id in self.typing_users and user_id in self.typing_users[conversation_id]:
                del self.typing_users[conversation_id][user_id]
            
            # Broadcast presence leave event
            asyncio.create_task(self.broadcast_presence_event(conversation_id, "leave", user_id))
            
            # Clean up empty conversations
            if not self.active_connections[conversation_id]:
                del self.active_connections[conversation_id]
                if conversation_id in self.user_presence:
                    del self.user_presence[conversation_id]
                if conversation_id in self.typing_users:
                    del self.typing_users[conversation_id]
    
    async def send_personal_message(self, message: Dict[str, Any], user_id: UUID, conversation_id: UUID):
        if conversation_id in self.active_connections and user_id in self.active_connections[conversation_id]:
            try:
                await self.active_connections[conversation_id][user_id].send_json(message)
            except Exception as e:
                print(f"Error sending personal message: {e}")
                # Remove broken connection
                self.disconnect(user_id, conversation_id)
    
    async def broadcast_to_conversation(self, event_type: str, payload: Dict[str, Any], conversation_id: UUID, exclude_user_id: Optional[UUID] = None):
        """Broadcast message in Supabase Realtime compatible format"""
        if conversation_id in self.active_connections:
            # Format message for Supabase compatibility
            message = {
                "type": "broadcast",
                "event": event_type,
                "payload": payload
            }
            
            disconnected_users = []
            for user_id, connection in self.active_connections[conversation_id].items():
                if exclude_user_id is None or user_id != exclude_user_id:
                    try:
                        await connection.send_json(message)
                    except Exception as e:
                        print(f"Error broadcasting to user {user_id}: {e}")
                        disconnected_users.append(user_id)
            
            # Clean up broken connections
            for user_id in disconnected_users:
                self.disconnect(user_id, conversation_id)
    
    async def broadcast_presence_event(self, conversation_id: UUID, event_type: str, user_id: UUID):
        """Broadcast presence events (join/leave)"""
        if conversation_id in self.user_presence:
            presence_payload = {
                "event": event_type,
                "user_id": str(user_id),
                "presence": dict(self.user_presence[conversation_id])
            }
            await self.broadcast_to_conversation("presence", presence_payload, conversation_id)
    
    async def handle_typing_indicator(self, user_id: UUID, conversation_id: UUID, is_typing: bool, user_info: Dict[str, Any] = None):
        """Handle typing indicators - Format compatible with frontend expectations"""
        if conversation_id not in self.typing_users:
            self.typing_users[conversation_id] = {}
        
        current_time = time.time()
        
        if is_typing:
            self.typing_users[conversation_id][user_id] = current_time
        elif user_id in self.typing_users[conversation_id]:
            del self.typing_users[conversation_id][user_id]
        
        # Get user info for typing event (compatible with frontend format)
        user_presence = self.user_presence.get(conversation_id, {}).get(user_id, {})
        
        # Broadcast typing event in frontend compatible format
        typing_payload = {
            "user_id": str(user_id),
            "username": user_presence.get("username", "Unknown"),
            "conversation_id": str(conversation_id),
            "is_typing": is_typing,
            "typing_users": [str(uid) for uid in self.typing_users[conversation_id].keys()]
        }
        # WebSocket broadcast
        await self.broadcast_to_conversation("typing", typing_payload, conversation_id, exclude_user_id=user_id)
        
        # Supabase Realtime broadcast (import supabase_realtime at top level)
        try:
            from app.services.supabase_realtime_service import supabase_realtime
            await supabase_realtime.broadcast_typing_event(
                conversation_id=conversation_id,
                typing_data=typing_payload
            )
        except Exception as e:
            print(f"Failed to broadcast typing to Supabase Realtime: {e}")
    
    def get_conversation_presence(self, conversation_id: UUID) -> Dict[str, Any]:
        """Get current presence for a conversation"""
        if conversation_id in self.user_presence:
            return dict(self.user_presence[conversation_id])
        return {}


manager = ConnectionManager()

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
        
        # Reload message with sender information for response
        message = user_chat_service.get_message_by_id(db, message.id)
        
        # Broadcast via WebSocket in Supabase Realtime compatible format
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
            
            # Broadcast to WebSocket connections
            await manager.broadcast_to_conversation("new_message", broadcast_payload, conversation_id)
            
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
        
        # Broadcast update via WebSocket and Supabase Realtime
        try:
            broadcast_payload = {
                "id": str(message.id),
                "content": message.content,
                "is_edited": message.is_edited,
                "updated_at": message.updated_at.isoformat() if message.updated_at else None
            }
            # WebSocket broadcast
            await manager.broadcast_to_conversation("update_message", broadcast_payload, message.conversation_id)
            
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
        if not message or message.sender_id != current_user["user_id"]:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Message not found or you don't have permission to delete it"
            )
        
        conversation_id = message.conversation_id
        success = user_chat_service.delete_message(db, message_id, current_user["user_id"])
        if not success:
            raise HTTPException(
                status_code=HTTP_404_NOT_FOUND, 
                detail="Message not found or you don't have permission to delete it"
            )
        
        # Broadcast deletion via WebSocket and Supabase Realtime
        try:
            broadcast_payload = {
                "id": str(message_id),
                "deleted_by": str(current_user["user_id"])
            }
            # WebSocket broadcast
            await manager.broadcast_to_conversation("delete_message", broadcast_payload, conversation_id)
            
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

# WebSocket endpoint for real-time chat (Supabase Realtime compatible)
@router.websocket("/ws/{conversation_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    conversation_id: UUID,
    token: str = Query(..., description="User authentication token"),
    db: Session = Depends(get_db)
):
    """
    WebSocket endpoint compatible with Supabase Realtime format.
    
    Handles events: new_message, update_message, delete_message, typing, presence
    Channel format: conversation:${conversationId}
    """
    user_id = None
    
    try:
        # Validate token
        payload = validate_token(token)
        if not payload:
            await websocket.close(code=4000, reason="Invalid token")
            return
        
        user_id = UUID(payload.get("user_id"))
        if not user_id:
            await websocket.close(code=4001, reason="User ID missing from token")
            return
        
        # Get user info for presence
        user_info = {
            "username": payload.get("username", "Unknown"),
            "email": payload.get("email", ""),
        }
        
        # Connect to WebSocket with presence
        await manager.connect(websocket, user_id, conversation_id, user_info)
        
        # Send connection confirmation
        await websocket.send_json({
            "type": "system",
            "event": "connected",
            "payload": {
                "channel": f"conversation:{conversation_id}",
                "user_id": str(user_id),
                "presence": manager.get_conversation_presence(conversation_id)
            }
        })
        
        # Main message loop
        while True:
            try:
                # Receive message from client
                data = await websocket.receive_json()
                event_type = data.get("type")
                event_data = data.get("payload", {})
                
                if event_type == "broadcast":
                    event_name = data.get("event")
                    # Handle typing as broadcast event (frontend compatibility)
                    if event_name == "typing":
                        await handle_typing_event(event_data, user_id, conversation_id)
                    else:
                        await handle_broadcast_event(event_name, event_data, user_id, conversation_id, db)
                elif event_type == "presence":
                    await handle_presence_event(event_data, user_id, conversation_id)
                elif event_type == "typing":
                    # Handle typing as direct type (alternative format)
                    await handle_typing_event(event_data, user_id, conversation_id)
                else:
                    # Echo unknown events for debugging
                    await websocket.send_json({
                        "type": "system",
                        "event": "echo",
                        "payload": {"received": data}
                    })
                    
            except WebSocketDisconnect:
                break
            except Exception as e:
                print(f"WebSocket message handling error: {e}")
                await websocket.send_json({
                    "type": "system",
                    "event": "error",
                    "payload": {"message": str(e)}
                })
                
    except Exception as e:
        print(f"WebSocket connection error: {e}")
        if websocket.client_state.name != "DISCONNECTED":
            try:
                await websocket.close(code=4003, reason=str(e)[:100])
            except:
                pass
    finally:
        # Cleanup
        if user_id:
            manager.disconnect(user_id, conversation_id)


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
                
                # Broadcast to all conversation members (WebSocket)
                await manager.broadcast_to_conversation("new_message", broadcast_payload, conversation_id)
                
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
                # WebSocket broadcast
                await manager.broadcast_to_conversation("update_message", broadcast_payload, conversation_id)
                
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
                # WebSocket broadcast
                await manager.broadcast_to_conversation("delete_message", broadcast_payload, conversation_id)
                
                # Supabase Realtime broadcast
                await supabase_realtime.broadcast_message_delete_event(
                    conversation_id=conversation_id,
                    delete_data=broadcast_payload
                )
                
    except Exception as e:
        print(f"Error handling broadcast event {event}: {e}")


async def handle_presence_event(payload: Dict[str, Any], user_id: UUID, conversation_id: UUID):
    """Handle presence events (join/leave)"""
    # Presence is automatically handled by ConnectionManager
    pass


async def handle_typing_event(payload: Dict[str, Any], user_id: UUID, conversation_id: UUID):
    """Handle typing indicator events - Support both formats for frontend compatibility"""
    is_typing = payload.get("is_typing", False)
    
    # Extract user info from payload if available (frontend format)
    user_info = {
        "username": payload.get("username", "Unknown"),
        "user_id": payload.get("user_id", str(user_id))
    }
    
    await manager.handle_typing_indicator(user_id, conversation_id, is_typing, user_info)


# Additional endpoints for frontend integration

@router.get("/conversations/{conversation_id}/presence", response_model=Dict[str, Any])
async def get_conversation_presence(
    conversation_id: UUID,
    current_user: dict = Depends(get_current_user)
):
    """Get current online users in a conversation"""
    try:
        presence = manager.get_conversation_presence(conversation_id)
        return {
            "conversation_id": str(conversation_id),
            "online_users": presence,
            "count": len(presence)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get presence: {str(e)}")


@router.post("/conversations/{conversation_id}/typing", status_code=204)
async def send_typing_indicator(
    conversation_id: UUID,
    is_typing: bool = Query(..., description="Whether user is typing"),
    current_user: dict = Depends(get_current_user)
):
    """Send typing indicator to conversation"""
    try:
        # Get user info for typing indicator
        user_info = {
            "username": current_user.get("username", "Unknown"),
            "email": current_user.get("email", "")
        }
        await manager.handle_typing_indicator(
            current_user["user_id"], 
            conversation_id, 
            is_typing,
            user_info
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send typing indicator: {str(e)}")


@router.get("/conversations/{conversation_id}/typing", response_model=Dict[str, Any])
async def get_typing_users(
    conversation_id: UUID,
    current_user: dict = Depends(get_current_user)
):
    """Get users currently typing in conversation"""
    try:
        if conversation_id in manager.typing_users:
            typing_user_ids = list(manager.typing_users[conversation_id].keys())
            return {
                "conversation_id": str(conversation_id),
                "typing_users": [str(uid) for uid in typing_user_ids],
                "count": len(typing_user_ids)
            }
        return {
            "conversation_id": str(conversation_id),
            "typing_users": [],
            "count": 0
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get typing users: {str(e)}")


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


@router.get("/ws/info")
async def get_websocket_info():
    """Get WebSocket connection information"""
    try:
        active_connections = {}
        for conv_id, users in manager.active_connections.items():
            active_connections[str(conv_id)] = {
                "user_count": len(users),
                "users": [str(uid) for uid in users.keys()]
            }
        
        return {
            "active_conversations": len(manager.active_connections),
            "total_connections": sum(len(users) for users in manager.active_connections.values()),
            "conversations": active_connections
        }
    except Exception as e:
        return {"error": str(e)}