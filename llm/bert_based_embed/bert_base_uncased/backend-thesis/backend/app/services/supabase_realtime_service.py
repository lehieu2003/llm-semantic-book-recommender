"""
Supabase Realtime service for chat functionality
"""
import os
import json
import asyncio
import logging
from typing import Dict, Any, Optional, Callable, List
from uuid import UUID
from datetime import datetime

from supabase import create_client, Client

from app.core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SupabaseRealtimeService:
    """Service for working with Supabase Realtime"""
    
    def __init__(self):
        """Initialize Supabase client"""
        self.supabase_url = settings.SUPABASE_URL
        self.supabase_key = settings.SUPABASE_KEY
        self.supabase: Optional[Client] = None
        self.subscribers: Dict[str, List[Callable]] = {}
        self._initialize()
    
    def _initialize(self):
        """Initialize Supabase client"""
        try:
            self.supabase = create_client(self.supabase_url, self.supabase_key)
            logger.info("Supabase client initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Supabase client: {e}")
            self.supabase = None
    
    async def subscribe_to_conversation(self, conversation_id: UUID, callback: Callable):
        """Subscribe to changes in a conversation's messages"""
        if not self.supabase:
            logger.error("Supabase client not initialized")
            return False
        
        channel_name = f"conversation:{str(conversation_id)}"
        
        # Add callback to subscribers list
        if channel_name not in self.subscribers:
            self.subscribers[channel_name] = []
        self.subscribers[channel_name].append(callback)
        
        # Set up subscription if this is the first subscriber
        if len(self.subscribers[channel_name]) == 1:
            try:
                # Subscribe to inserts in chat_messages table for this conversation
                self.supabase.table("chat_messages") \
                    .on("INSERT", self._handle_new_message) \
                    .eq("conversation_id", str(conversation_id)) \
                    .subscribe()
                
                logger.info(f"Subscribed to conversation: {conversation_id}")
                return True
            except Exception as e:
                logger.error(f"Failed to subscribe to conversation: {e}")
                return False
        return True
    
    async def unsubscribe_from_conversation(self, conversation_id: UUID, callback: Callable):
        """Unsubscribe from changes in a conversation"""
        channel_name = f"conversation:{str(conversation_id)}"
        
        if channel_name in self.subscribers:
            # Remove callback from subscribers list
            if callback in self.subscribers[channel_name]:
                self.subscribers[channel_name].remove(callback)
            
            # If no more subscribers, remove the subscription
            if not self.subscribers[channel_name]:
                try:
                    # Remove subscription
                    self.supabase.remove_subscription(f"chat_messages:{str(conversation_id)}")
                    del self.subscribers[channel_name]
                    logger.info(f"Unsubscribed from conversation: {conversation_id}")
                except Exception as e:
                    logger.error(f"Failed to unsubscribe from conversation: {e}")
    
    async def _handle_new_message(self, payload):
        """Handle new message events from Supabase Realtime"""
        try:
            # Extract data from payload
            new_record = payload.get("new", {})
            conversation_id = new_record.get("conversation_id")
            
            if not conversation_id:
                logger.error("No conversation_id in payload")
                return
            
            channel_name = f"conversation:{conversation_id}"
            
            # Notify all subscribers for this conversation
            if channel_name in self.subscribers:
                for callback in self.subscribers[channel_name]:
                    try:
                        await callback(new_record)
                    except Exception as e:
                        logger.error(f"Error in subscriber callback: {e}")
        except Exception as e:
            logger.error(f"Error handling new message: {e}")
    
    async def send_message(self, conversation_id: UUID, user_id: UUID, content: str, 
                          book_id: Optional[str] = None, book_comment: Optional[str] = None):
        """Send a new message to a conversation via Supabase"""
        if not self.supabase:
            logger.error("Supabase client not initialized")
            return None
        
        try:
            # First, insert the message
            message_data = {
                "conversation_id": str(conversation_id),
                "sender_id": str(user_id),
                "content": content,
                "created_at": datetime.now().isoformat(),
                "is_edited": False,
                "is_deleted": False
            }
            
            result = self.supabase.table("chat_messages").insert(message_data).execute()
            
            if not result.data:
                logger.error("Failed to insert message")
                return None
            
            message_id = result.data[0].get("id")
            
            # If book is shared, add book share record
            if book_id:
                book_share_data = {
                    "message_id": message_id,
                    "book_id": book_id,
                    "comment": book_comment,
                    "created_at": datetime.now().isoformat()
                }
                
                self.supabase.table("book_shares").insert(book_share_data).execute()
            
            return result.data[0]
        
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return None

    async def broadcast_message_event(self, conversation_id: UUID, message_data: Dict[str, Any]):
        """
        Broadcast a message event via Supabase Realtime without inserting to database.
        This is used when message is already saved to local database.
        """
        if not self.supabase:
            logger.error("Supabase client not initialized")
            return False
        
        try:
            channel_name = f"conversation:{str(conversation_id)}"
            
            # Create the realtime channel if it doesn't exist
            channel = self.supabase.channel(channel_name)
            
            # Broadcast the message event
            channel.send({
                'type': 'broadcast',
                'event': 'new_message',
                'payload': message_data
            })
            
            logger.info(f"Broadcasted message event to channel: {channel_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error broadcasting message event: {e}")
            return False

    async def broadcast_message_update_event(self, conversation_id: UUID, update_data: Dict[str, Any]):
        """Broadcast message update event via Supabase Realtime"""
        if not self.supabase:
            logger.error("Supabase client not initialized")
            return False
        
        try:
            channel_name = f"conversation:{str(conversation_id)}"
            channel = self.supabase.channel(channel_name)
            
            channel.send({
                'type': 'broadcast',
                'event': 'update_message',
                'payload': update_data
            })
            
            logger.info(f"Broadcasted message update event to channel: {channel_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error broadcasting message update event: {e}")
            return False

    async def broadcast_message_delete_event(self, conversation_id: UUID, delete_data: Dict[str, Any]):
        """Broadcast message delete event via Supabase Realtime"""
        if not self.supabase:
            logger.error("Supabase client not initialized")
            return False
        
        try:
            channel_name = f"conversation:{str(conversation_id)}"
            channel = self.supabase.channel(channel_name)
            
            channel.send({
                'type': 'broadcast',
                'event': 'delete_message',
                'payload': delete_data
            })
            
            logger.info(f"Broadcasted message delete event to channel: {channel_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error broadcasting message delete event: {e}")
            return False

    async def broadcast_typing_event(self, conversation_id: UUID, typing_data: Dict[str, Any]):
        """Broadcast typing event via Supabase Realtime"""
        if not self.supabase:
            logger.error("Supabase client not initialized")
            return False
        
        try:
            channel_name = f"conversation:{str(conversation_id)}"
            channel = self.supabase.channel(channel_name)
            
            channel.send({
                'type': 'broadcast',
                'event': 'typing',
                'payload': typing_data
            })
            
            logger.info(f"Broadcasted typing event to channel: {channel_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error broadcasting typing event: {e}")
            return False


# Create a singleton instance
supabase_realtime = SupabaseRealtimeService()