import os
import psycopg
from dotenv import load_dotenv
import uuid
import json
import traceback
from datetime import datetime

# Load environment variables
load_dotenv()

# Database configuration
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT", "5432")

def get_db_connection():
    """Create and return a database connection."""
    try:
        conn = psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT
        )
        return conn
    except psycopg.OperationalError as e:
        print(f"❌ Database connection error: {e}")
        raise

def create_chat_history_tables():
    """Create chat sessions and chat messages tables if they don't exist."""
    commands = (
        # Chat sessions table
        """
        CREATE TABLE IF NOT EXISTS chat_sessions_bert_base (
            session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            title VARCHAR(255) NOT NULL DEFAULT 'New Chat',
            model_type VARCHAR(50) NOT NULL DEFAULT 'bert-base-uncased',
            user_id UUID,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_user_id_session FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );
        """,
        # Chat messages table
        """
        CREATE TABLE IF NOT EXISTS chat_messages_bert_base (
            message_id SERIAL PRIMARY KEY,
            session_id UUID REFERENCES chat_sessions_bert_base(session_id) ON DELETE CASCADE,
            message_type VARCHAR(10) NOT NULL CHECK (message_type IN ('user', 'bot')),
            message_content TEXT NOT NULL,
            search_type VARCHAR(20),
            intent_data JSONB,
            books_data JSONB,
            user_id UUID,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_user_id_message FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );
        """,
        # Index for faster queries
        """
        CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id 
        ON chat_messages_bert_base(session_id, created_at);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_chat_sessions_updated_at 
        ON chat_sessions_bert_base(updated_at DESC);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_id 
        ON chat_sessions_bert_base(user_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_chat_messages_user_id 
        ON chat_messages_bert_base(user_id);
        """
    )
    
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            for command in commands:
                cur.execute(command)
        conn.commit()
        print("✅ Chat history tables for BERT-base-uncased created successfully.")
    except (Exception, psycopg.DatabaseError) as error:
        print(f"❌ Error creating chat history tables: {error}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

def migrate_add_user_id_column():
    """Migration function to add user_id column to chat tables and update data type to UUID."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if user_id column exists in chat_sessions_bert_base and its data type
            cur.execute("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'chat_sessions_bert_base' AND column_name = 'user_id';
            """)
            session_column = cur.fetchone()
            
            if not session_column:
                # Add user_id column as UUID type
                cur.execute("""
                    ALTER TABLE chat_sessions_bert_base
                    ADD COLUMN user_id UUID;
                """)
                print("✅ Added user_id UUID column to chat_sessions_bert_base table")
            elif session_column[1] == 'character varying':
                # Drop existing foreign key constraint if exists
                cur.execute("""
                    ALTER TABLE IF EXISTS chat_sessions_bert_base
                    DROP CONSTRAINT IF EXISTS fk_user_id_session;
                """)
                
                # Change data type from VARCHAR to UUID
                cur.execute("""
                    ALTER TABLE chat_sessions_bert_base
                    ALTER COLUMN user_id TYPE UUID USING user_id::UUID;
                """)
                print("✅ Updated user_id column to UUID type in chat_sessions_bert_base table")
            
            # Add foreign key constraint for chat_sessions_bert_base
            cur.execute("""
                ALTER TABLE chat_sessions_bert_base
                DROP CONSTRAINT IF EXISTS fk_user_id_session;
            """)
            cur.execute("""
                ALTER TABLE chat_sessions_bert_base
                ADD CONSTRAINT fk_user_id_session 
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE;
            """)
            
            # Check if user_id column exists in chat_messages_bert_base and its data type
            cur.execute("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'chat_messages_bert_base' AND column_name = 'user_id';
            """)
            message_column = cur.fetchone()
            
            if not message_column:
                # Add user_id column as UUID type
                cur.execute("""
                    ALTER TABLE chat_messages_bert_base
                    ADD COLUMN user_id UUID;
                """)
                print("✅ Added user_id UUID column to chat_messages_bert_base table")
            elif message_column[1] == 'character varying':
                # Drop existing foreign key constraint if exists
                cur.execute("""
                    ALTER TABLE IF EXISTS chat_messages_bert_base
                    DROP CONSTRAINT IF EXISTS fk_user_id_message;
                """)
                
                # Change data type from VARCHAR to UUID
                cur.execute("""
                    ALTER TABLE chat_messages_bert_base
                    ALTER COLUMN user_id TYPE UUID USING user_id::UUID;
                """)
                print("✅ Updated user_id column to UUID type in chat_messages_bert_base table")
            
            # Add foreign key constraint for chat_messages_bert_base
            cur.execute("""
                ALTER TABLE chat_messages_bert_base
                DROP CONSTRAINT IF EXISTS fk_user_id_message;
            """)
            cur.execute("""
                ALTER TABLE chat_messages_bert_base
                ADD CONSTRAINT fk_user_id_message 
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE;
            """)
            
            # Add indexes for better performance
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_id 
                ON chat_sessions_bert_base(user_id);
            """)
            
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_messages_user_id 
                ON chat_messages_bert_base(user_id);
            """)
            
            print("✅ Added foreign key constraints and indexes for user_id columns")
                
        conn.commit()
        return True
    except Exception as e:
        print(f"❌ Error in migration to add user_id column: {e}")
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def create_chat_session(title="New Chat", user_id=None):
    """Create a new chat session and return session_id."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            if user_id:
                # Ensure user_id is a valid UUID string
                if isinstance(user_id, str):
                    cur.execute(
                        """
                        INSERT INTO chat_sessions_bert_base (title, user_id) 
                        VALUES (%s, %s::UUID) 
                        RETURNING session_id;
                        """, 
                        (title, user_id)
                    )
                else:
                    cur.execute(
                        """
                        INSERT INTO chat_sessions_bert_base (title, user_id) 
                        VALUES (%s, %s) 
                        RETURNING session_id;
                        """, 
                        (title, user_id)
                    )
            else:
                # Get guest user ID for backward compatibility
                cur.execute("SELECT user_id FROM users WHERE username = 'guest' LIMIT 1")
                guest_result = cur.fetchone()
                guest_user_id = guest_result[0] if guest_result else None
                
                cur.execute(
                    """
                    INSERT INTO chat_sessions_bert_base (title, user_id) 
                    VALUES (%s, %s) 
                    RETURNING session_id;
                    """, 
                    (title, guest_user_id)
                )
            session_id = cur.fetchone()[0]
        conn.commit()
        return str(session_id)
    except Exception as e:
        print(f"❌ Error creating chat session: {e}")
        traceback.print_exc()
        if conn:
            conn.rollback()
        return None
    finally:
        if conn:
            conn.close()

def get_all_chat_sessions(user_id=None):
    """Get all chat sessions with metadata for a specific user or all sessions."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            if user_id:
                cur.execute(
                    """
                    SELECT 
                        cs.session_id,
                        cs.title,
                        cs.created_at,
                        cs.updated_at,
                        COUNT(cm.message_id) as message_count
                    FROM chat_sessions_bert_base cs
                    LEFT JOIN chat_messages_bert_base cm ON cs.session_id = cm.session_id
                    WHERE cs.user_id = %s
                    GROUP BY cs.session_id, cs.title, cs.created_at, cs.updated_at
                    ORDER BY cs.updated_at DESC;
                    """,
                    (user_id,)
                )
            else:
                cur.execute(
                    """
                    SELECT 
                        cs.session_id,
                        cs.title,
                        cs.created_at,
                        cs.updated_at,
                        COUNT(cm.message_id) as message_count
                    FROM chat_sessions_bert_base cs
                    LEFT JOIN chat_messages_bert_base cm ON cs.session_id = cm.session_id
                    GROUP BY cs.session_id, cs.title, cs.created_at, cs.updated_at
                    ORDER BY cs.updated_at DESC;
                    """
                )
            sessions = []
            for row in cur.fetchall():
                sessions.append({
                    'session_id': str(row[0]),
                    'title': row[1],
                    'created_at': row[2].isoformat(),
                    'updated_at': row[3].isoformat(),
                    'message_count': row[4]
                })
            return sessions
    except Exception as e:
        print(f"❌ Error getting chat sessions: {e}")
        return []
    finally:
        if conn:
            conn.close()

def get_chat_history(session_id):
    """Get chat history for a specific session."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Get session metadata
            cur.execute(
                "SELECT title, created_at, updated_at FROM chat_sessions_bert_base WHERE session_id = %s",
                (session_id,)
            )
            session_data = cur.fetchone()
            if not session_data:
                return {'history': [], 'metadata': {}}
            
            # Get messages
            cur.execute(
                """
                SELECT message_type, message_content, search_type, intent_data, books_data, created_at
                FROM chat_messages_bert_base 
                WHERE session_id = %s 
                ORDER BY created_at ASC
                """,
                (session_id,)
            )
            
            history = []
            for row in cur.fetchall():
                message = {
                    'type': row[0],
                    'message': row[1],
                    'timestamp': row[5].isoformat()
                }
                if row[0] == 'bot':
                    message['search_type'] = row[2]
                    message['books'] = row[4] if row[4] else []
                history.append(message)
            
            metadata = {
                'title': session_data[0],
                'created_at': session_data[1].isoformat(),
                'updated_at': session_data[2].isoformat()
            }
            
            return {'history': history, 'metadata': metadata}
    except Exception as e:
        print(f"❌ Error getting chat history: {e}")
        return {'history': [], 'metadata': {}}
    finally:
        if conn:
            conn.close()

def save_chat_message(session_id, message_type, message_content, search_type=None, intent_data=None, books_data=None, user_id=None):
    """Save a chat message to the database."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Insert message with proper UUID handling
            if user_id and isinstance(user_id, str):
                cur.execute(
                    """
                    INSERT INTO chat_messages_bert_base 
                    (session_id, message_type, message_content, search_type, intent_data, books_data, user_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s::UUID)
                    """,
                    (session_id, message_type, message_content, search_type, 
                     json.dumps(intent_data) if intent_data else None,
                     json.dumps(books_data) if books_data else None,
                     user_id)
                )
            else:
                cur.execute(
                    """
                    INSERT INTO chat_messages_bert_base 
                    (session_id, message_type, message_content, search_type, intent_data, books_data, user_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (session_id, message_type, message_content, search_type, 
                     json.dumps(intent_data) if intent_data else None,
                     json.dumps(books_data) if books_data else None,
                     user_id)
                )
            
            # Update session timestamp
            cur.execute(
                "UPDATE chat_sessions_bert_base SET updated_at = CURRENT_TIMESTAMP WHERE session_id = %s",
                (session_id,)
            )
        conn.commit()
        return True
    except Exception as e:
        print(f"❌ Error saving chat message: {e}")
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def update_session_title(session_id, new_title):
    """Update the title of a chat session."""
    conn = None
    try:
        print(f"🔄 Updating session {session_id} title to: '{new_title}'")
        
        # Validate inputs
        if not session_id or not new_title:
            print(f"❌ Invalid input: session_id='{session_id}', new_title='{new_title}'")
            return False
        
        conn = get_db_connection()
        with conn.cursor() as cur:
            # First check if session exists
            cur.execute(
                "SELECT session_id FROM chat_sessions_bert_base WHERE session_id = %s",
                (session_id,)
            )
            if not cur.fetchone():
                print(f"❌ Session {session_id} not found in database")
                return False
            
            # Update the title
            cur.execute(
                """
                UPDATE chat_sessions_bert_base 
                SET title = %s, updated_at = CURRENT_TIMESTAMP 
                WHERE session_id = %s
                """,
                (new_title, session_id)
            )
            rows_affected = cur.rowcount
            print(f"🔄 Rows affected by update: {rows_affected}")
        
        conn.commit()
        success = rows_affected > 0
        print(f"✅ Session title update {'successful' if success else 'failed'}")
        return success
        
    except Exception as e:
        print(f"❌ Error updating session title: {e}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def delete_chat_session(session_id):
    """Delete a chat session and all its messages."""
    conn = None
    try:
        print(f"🔄 Attempting to delete chat session: {session_id}")
        
        # Validate session_id
        if not session_id:
            print("❌ Invalid session ID: empty or None")
            return False
            
        conn = get_db_connection()
        if not conn:
            print("❌ Failed to establish database connection")
            return False
            
        with conn.cursor() as cur:
            # First check if session exists
            cur.execute(
                "SELECT session_id FROM chat_sessions_bert_base WHERE session_id = %s",
                (session_id,)
            )
            if not cur.fetchone():
                print(f"❌ Session ID not found: {session_id}")
                return False
                
            # Delete chat messages first (to handle foreign key constraints)
            cur.execute(
                "DELETE FROM chat_messages_bert_base WHERE session_id = %s",
                (session_id,)
            )
            messages_deleted = cur.rowcount
            print(f"🗑️ Deleted {messages_deleted} messages for session {session_id}")
            
            # Then delete the session
            cur.execute(
                "DELETE FROM chat_sessions_bert_base WHERE session_id = %s",
                (session_id,)
            )
            session_deleted = cur.rowcount > 0
            print(f"🗑️ Session deletion {'successful' if session_deleted else 'failed'}: {session_id}")
            
        conn.commit()
        return True
    except Exception as e:
        print(f"❌ Error deleting chat session: {e}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def clear_chat_history(session_id):
    """Clear all messages from a chat session."""
    conn = None
    try:
        print(f"🔄 Attempting to clear messages for chat session: {session_id}")
        
        # Validate session_id
        if not session_id:
            print("❌ Invalid session ID: empty or None")
            return False
            
        conn = get_db_connection()
        if not conn:
            print("❌ Failed to establish database connection")
            return False
            
        with conn.cursor() as cur:
            # First check if session exists
            cur.execute(
                "SELECT session_id FROM chat_sessions_bert_base WHERE session_id = %s",
                (session_id,)
            )
            if not cur.fetchone():
                print(f"❌ Session ID not found: {session_id}")
                return False
                
            # Delete only the messages, not the session
            cur.execute(
                "DELETE FROM chat_messages_bert_base WHERE session_id = %s",
                (session_id,)
            )
            messages_deleted = cur.rowcount
            print(f"🗑️ Deleted {messages_deleted} messages for session {session_id}")
            
            # Update the session's timestamp
            cur.execute(
                "UPDATE chat_sessions_bert_base SET updated_at = CURRENT_TIMESTAMP WHERE session_id = %s",
                (session_id,)
            )
            session_updated = cur.rowcount > 0
            print(f"⏱️ Session timestamp update {'successful' if session_updated else 'failed'}")
            
        conn.commit()
        return True
    except Exception as e:
        print(f"❌ Error clearing chat history: {e}")
        import traceback
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    print("🚀 Creating chat history tables for BERT-base-uncased...")
    create_chat_history_tables()
    print("✅ Chat history tables setup completed!")
