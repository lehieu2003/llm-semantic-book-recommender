"""
Create pending_registrations table for temporary user registration data.
Users are only moved to the main 'users' table after email verification.
"""
import psycopg
import os
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv("DB_HOST")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT", "5432")

def create_pending_registrations_table():
    """Create pending_registrations table."""
    try:
        conn = psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT
        )
        
        with conn.cursor() as cur:
            # Create pending_registrations table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS pending_registrations (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(100) UNIQUE NOT NULL,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    full_name VARCHAR(255),
                    verification_token VARCHAR(255) UNIQUE NOT NULL,
                    verification_sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    verification_expires_at TIMESTAMP NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            # Create indexes for better performance
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_pending_verification_token 
                ON pending_registrations(verification_token);
            """)
            
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_pending_email 
                ON pending_registrations(email);
            """)
            
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_pending_username 
                ON pending_registrations(username);
            """)
            
            conn.commit()
            print("✅ Table 'pending_registrations' created successfully!")
            
    except Exception as e:
        print(f"❌ Error creating pending_registrations table: {e}")
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    create_pending_registrations_table()
