"""
Script to create user chat related tables in the database.
"""
import os
import sys
import psycopg
import uuid
from dotenv import load_dotenv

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

def create_user_chat_tables():
    """Create user chat related tables in the database"""
    commands = (
        """
        CREATE TABLE IF NOT EXISTS user_connections (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL,
            connected_user_id UUID NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (connected_user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS chat_conversations (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(100),
            is_group BOOLEAN DEFAULT FALSE,
            created_by UUID,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            description TEXT,
            avatar_url VARCHAR(255),
            is_reading_club BOOLEAN DEFAULT FALSE,
            FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE SET NULL
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS conversation_members (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            conversation_id UUID NOT NULL,
            user_id UUID NOT NULL,
            role VARCHAR(20) NOT NULL DEFAULT 'member',
            joined_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            last_read_at TIMESTAMP WITH TIME ZONE,
            FOREIGN KEY (conversation_id) REFERENCES chat_conversations(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS chat_messages (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            conversation_id UUID NOT NULL,
            sender_id UUID NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            is_edited BOOLEAN DEFAULT FALSE,
            is_deleted BOOLEAN DEFAULT FALSE,
            FOREIGN KEY (conversation_id) REFERENCES chat_conversations(id) ON DELETE CASCADE,
            FOREIGN KEY (sender_id) REFERENCES users(user_id) ON DELETE CASCADE
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS book_shares (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            message_id UUID NOT NULL,
            book_id VARCHAR(13) NOT NULL,
            comment TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (message_id) REFERENCES chat_messages(id) ON DELETE CASCADE,
            FOREIGN KEY (book_id) REFERENCES books(isbn13) ON DELETE CASCADE
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS reading_club_books (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            club_id UUID NOT NULL,
            book_id VARCHAR(13) NOT NULL,
            added_by UUID,
            status VARCHAR(20) DEFAULT 'current',
            start_date TIMESTAMP WITH TIME ZONE,
            end_date TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (club_id) REFERENCES chat_conversations(id) ON DELETE CASCADE,
            FOREIGN KEY (book_id) REFERENCES books(isbn13) ON DELETE CASCADE,
            FOREIGN KEY (added_by) REFERENCES users(user_id) ON DELETE SET NULL
        );
        """,
        # Tạo indexes cho hiệu suất truy vấn tốt hơn
        """
        CREATE INDEX IF NOT EXISTS idx_user_connections_user_id ON user_connections(user_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_user_connections_connected_user_id ON user_connections(connected_user_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_chat_conversations_created_by ON chat_conversations(created_by);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_conversation_members_conversation_id ON conversation_members(conversation_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_conversation_members_user_id ON conversation_members(user_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_chat_messages_conversation_id ON chat_messages(conversation_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_chat_messages_sender_id ON chat_messages(sender_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_book_shares_message_id ON book_shares(message_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_book_shares_book_id ON book_shares(book_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_reading_club_books_club_id ON reading_club_books(club_id);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_reading_club_books_book_id ON reading_club_books(book_id);
        """
    )
    
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            for command in commands:
                cur.execute(command)
        conn.commit()
        print("✅ User chat tables created successfully!")
        return True
    except (Exception, psycopg.DatabaseError) as error:
        print(f"❌ Error creating user chat tables: {error}")
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    create_user_chat_tables()