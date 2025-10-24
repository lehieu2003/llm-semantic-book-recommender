"""
Migration script to ensure users.role uses lowercase ENUM values
"""
import os
import sys
import psycopg
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database configuration
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "Lehieu2003")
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

def migrate_user_role():
    """Migrate users.role to use lowercase ENUM values"""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Step 1: Check if enum type already exists
            print("Step 1: Checking if enum type exists...")
            cur.execute("SELECT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'user_role');")
            enum_exists = cur.fetchone()[0]
            
            if enum_exists:
                print("✅ Enum type already exists, recreating to ensure correct values...")
                # First, change the column back to varchar if it's already enum
                try:
                    cur.execute("ALTER TABLE users ALTER COLUMN role TYPE VARCHAR(20);")
                    print("✅ Column converted back to VARCHAR")
                except Exception as e:
                    print(f"Column was already VARCHAR or error: {e}")
                
                # Drop the enum type
                cur.execute("DROP TYPE IF EXISTS user_role CASCADE;")
                print("✅ Enum type dropped")
            
            # Step 2: Update existing data to use lowercase values
            print("Step 2: Updating existing data to lowercase...")
            cur.execute("""
                UPDATE users 
                SET role = CASE 
                    WHEN UPPER(role) = 'ADMIN' THEN 'admin'
                    WHEN UPPER(role) = 'USER' THEN 'user'
                    ELSE 'user'
                END;
            """)
            affected_rows = cur.rowcount
            print(f"✅ Data updated to lowercase ({affected_rows} rows affected)")
            
            # Step 3: Create the enum type
            print("Step 3: Creating enum type...")
            cur.execute("CREATE TYPE user_role AS ENUM ('user', 'admin');")
            print("✅ Enum type created")
            
            # Step 4: Alter the column to use the enum type
            print("Step 4: Converting column to enum type...")
            cur.execute("""
                ALTER TABLE users 
                ALTER COLUMN role TYPE user_role 
                USING role::user_role;
            """)
            print("✅ Column converted to enum type")
            
            # Step 5: Update the default value to use the enum
            print("Step 5: Setting default value...")
            cur.execute("""
                ALTER TABLE users 
                ALTER COLUMN role SET DEFAULT 'user'::user_role;
            """)
            print("✅ Default value set")
        
        conn.commit()
        print("✅ Migration completed successfully!")
        return True
        
    except Exception as error:
        print(f"❌ Error during migration: {error}")
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def verify_migration():
    """Verify that the migration was successful"""
    conn = None
    try:
        print("\n🔍 Verifying migration...")
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if enum type exists
            cur.execute("SELECT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'user_role');")
            enum_exists = cur.fetchone()[0]
            print(f"Enum type exists: {enum_exists}")
            
            # Check column type
            cur.execute("""
                SELECT data_type, udt_name 
                FROM information_schema.columns 
                WHERE table_name = 'users' AND column_name = 'role';
            """)
            column_info = cur.fetchone()
            print(f"Column type: {column_info}")
            
            # Check enum values
            cur.execute("""
                SELECT e.enumlabel 
                FROM pg_enum e 
                JOIN pg_type t ON e.enumtypid = t.oid 
                WHERE t.typname = 'user_role' 
                ORDER BY e.enumsortorder;
            """)
            enum_values = [row[0] for row in cur.fetchall()]
            print(f"Enum values: {enum_values}")
            
            # Check sample data
            cur.execute("SELECT role, COUNT(*) FROM users GROUP BY role;")
            role_counts = cur.fetchall()
            print(f"Role distribution: {role_counts}")
            
            if enum_exists and column_info[0] == 'USER-DEFINED' and set(enum_values) == {'user', 'admin'}:
                print("✅ Migration verified successfully!")
                return True
            else:
                print("❌ Migration verification failed!")
                return False
                
    except Exception as error:
        print(f"❌ Error during verification: {error}")
        return False
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    print("🔄 Starting user_role migration...")
    success = migrate_user_role()
    
    if success:
        verify_migration()
        sys.exit(0)
    else:
        sys.exit(1)
