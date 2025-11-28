#!/usr/bin/env python3
"""
Create OTP verifications table for mobile email verification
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


def create_otp_verifications_table():
    """Create otp_verifications table for mobile email verification."""
    
    connection = None
    try:
        # Connect to PostgreSQL database
        connection = psycopg.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASS,
            dbname=DB_NAME,
            port=DB_PORT
        )
        
        print(f"✅ Connected to PostgreSQL database: {DB_NAME}")
        
        cursor = connection.cursor()
        
        # Create otp_verifications table (PostgreSQL syntax)
        create_table_query = """
        CREATE TABLE IF NOT EXISTS otp_verifications (
            id SERIAL PRIMARY KEY,
            email VARCHAR(255) NOT NULL UNIQUE,
            otp_code CHAR(6) NOT NULL,
            otp_expires_at TIMESTAMP NOT NULL,
            attempts INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
        
        cursor.execute(create_table_query)
        
        # Create indexes
        index_queries = [
            "CREATE INDEX IF NOT EXISTS idx_otp_email ON otp_verifications(email);",
            "CREATE INDEX IF NOT EXISTS idx_otp_expires_at ON otp_verifications(otp_expires_at);",
            "CREATE INDEX IF NOT EXISTS idx_otp_created_at ON otp_verifications(created_at);"
        ]
        
        for index_query in index_queries:
            cursor.execute(index_query)
        
        # Create trigger for updated_at (PostgreSQL doesn't have ON UPDATE CURRENT_TIMESTAMP)
        trigger_function_query = """
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = CURRENT_TIMESTAMP;
            RETURN NEW;
        END;
        $$ language 'plpgsql';
        """
        
        cursor.execute(trigger_function_query)
        
        trigger_query = """
        DROP TRIGGER IF EXISTS update_otp_verifications_updated_at ON otp_verifications;
        CREATE TRIGGER update_otp_verifications_updated_at
            BEFORE UPDATE ON otp_verifications
            FOR EACH ROW
            EXECUTE FUNCTION update_updated_at_column();
        """
        
        cursor.execute(trigger_query)
        
        connection.commit()
        
        print("✅ OTP verifications table created successfully!")
        print("✅ Indexes created successfully!")
        print("✅ Update trigger created successfully!")
        
        # Show table structure
        cursor.execute("""
            SELECT column_name, data_type, is_nullable, column_default 
            FROM information_schema.columns 
            WHERE table_name = 'otp_verifications'
            ORDER BY ordinal_position;
        """)
        columns = cursor.fetchall()
        
        print("\n📋 Table structure:")
        for column in columns:
            print(f"  - {column[0]}: {column[1]} (nullable: {column[2]}) (default: {column[3] or 'None'})")
            
    except Exception as e:
        print(f"❌ Error while connecting to PostgreSQL: {e}")
        if connection:
            connection.rollback()
        
    finally:
        if connection:
            cursor.close()
            connection.close()
            print("\n🔌 PostgreSQL connection closed")

def main():
    """Main function to create OTP verifications table."""
    print("🚀 Creating OTP verifications table for mobile email verification...")
    create_otp_verifications_table()

if __name__ == "__main__":
    main()