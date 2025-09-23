import os
import psycopg
import bcrypt
import uuid
import traceback
from dotenv import load_dotenv
from datetime import datetime, timedelta
import jwt

# Load environment variables
load_dotenv()

# Database configuration
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT", "5432")

# JWT configuration
JWT_SECRET = os.getenv("JWT_SECRET", "your-jwt-secret-key-change-this")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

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

def create_user_tables():
    """Create users table and update chat tables to link to users."""
    commands = (
        # Users table with role support
        """
        DO $$ 
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'user_role') THEN
                CREATE TYPE user_role AS ENUM ('user', 'admin');
            END IF;
        END $$;
        """,
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            username VARCHAR(50) UNIQUE NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            full_name VARCHAR(100),
            role user_role DEFAULT 'user',
            is_active BOOLEAN DEFAULT TRUE,
            last_login TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
        """,
        # Add role column to existing users table if not exists
        """
        DO $$ 
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                          WHERE table_name='users' AND column_name='role') THEN
                ALTER TABLE users ADD COLUMN role user_role DEFAULT 'user';
            END IF;
        END $$;
        """,
        # Create indexes for better performance
        """
        CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
        """,
        # # Create default users
        # """
        # DO $$
        # DECLARE
        #     guest_user_id UUID;
        # BEGIN
        #     -- Create or get guest user
        #     INSERT INTO users (username, email, password_hash, full_name, role)
        #     VALUES ('guest', 'guest@example.com', '$2b$12$dummy.hash.for.guest.user', 'Guest User', 'user')
        #     ON CONFLICT (username) DO NOTHING;
            
        #     -- Create default admin if not exists
        #     INSERT INTO users (username, email, password_hash, full_name, role)
        #     VALUES ('admin', 'admin@example.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj3CsBaK4.GW', 'System Admin', 'admin')
        #     ON CONFLICT (username) DO NOTHING;
        # END $$;
        # """
    )
    
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            for command in commands:
                cur.execute(command)
        conn.commit()
        print("✅ User tables created successfully.")
    except (Exception, psycopg.DatabaseError) as error:
        print(f"❌ Error creating user tables: {error}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its hash."""
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def generate_jwt_token(user_id: str, username: str, role: str = 'user') -> str:
    """Generate JWT token for user."""
    payload = {
        'user_id': user_id,
        'username': username,
        'role': role,
        'exp': datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS),
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_jwt_token(token: str) -> dict:
    """Verify JWT token and return payload."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

def register_user(username: str, email: str, password: str, full_name: str = None, role: str = 'user') -> dict:
    """Register a new user."""
    conn = None
    try:
        # Validate input
        if not username or not email or not password:
            return {"success": False, "message": "Username, email, and password are required"}
        
        if len(password) < 6:
            return {"success": False, "message": "Password must be at least 6 characters long"}
        
        if role not in ['user', 'admin']:
            role = 'user'  # Default to user if invalid role
        
        # Hash password
        password_hash = hash_password(password)
        
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if username or email already exists
            cur.execute(
                "SELECT username, email FROM users WHERE username = %s OR email = %s",
                (username, email)
            )
            existing = cur.fetchone()
            
            if existing:
                if existing[0] == username:
                    return {"success": False, "message": "Username already exists"}
                else:
                    return {"success": False, "message": "Email already exists"}
            
            # Insert new user
            cur.execute(
                """
                INSERT INTO users (username, email, password_hash, full_name, role) 
                VALUES (%s, %s, %s, %s, %s) 
                RETURNING user_id, username, email, full_name, role, created_at;
                """,
                (username, email, password_hash, full_name, role)
            )
            user_data = cur.fetchone()
            
        conn.commit()
        
        # Generate JWT token
        token = generate_jwt_token(str(user_data[0]), user_data[1], user_data[4])
        
        return {
            "success": True,
            "message": "User registered successfully",
            "user": {
                "user_id": str(user_data[0]),
                "username": user_data[1],
                "email": user_data[2],
                "full_name": user_data[3],
                "role": user_data[4],
                "created_at": user_data[5].isoformat()
            },
            "token": token
        }
        
    except Exception as e:
        print(f"❌ Error registering user: {e}")
        traceback.print_exc()
        if conn:
            conn.rollback()
        return {"success": False, "message": "Registration failed"}
    finally:
        if conn:
            conn.close()

def login_user(username: str, password: str) -> dict:
    """Login user with username/email and password."""
    conn = None
    try:
        if not username or not password:
            return {"success": False, "message": "Username and password are required"}
        
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Find user by username or email
            cur.execute(
                """
                SELECT user_id, username, email, password_hash, full_name, role, is_active 
                FROM users 
                WHERE (username = %s OR email = %s) AND is_active = TRUE
                """,
                (username, username)
            )
            user_data = cur.fetchone()
            
            if not user_data:
                return {"success": False, "message": "Invalid username or password"}
            
            # Verify password
            if not verify_password(password, user_data[3]):
                return {"success": False, "message": "Invalid username or password"}
            
            # Update last login
            cur.execute(
                "UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE user_id = %s",
                (user_data[0],)
            )
            
        conn.commit()
        
        # Generate JWT token
        token = generate_jwt_token(str(user_data[0]), user_data[1], user_data[5])
        
        return {
            "success": True,
            "message": "Login successful",
            "user": {
                "user_id": str(user_data[0]),
                "username": user_data[1],
                "email": user_data[2],
                "full_name": user_data[4],
                "role": user_data[5]
            },
            "token": token
        }
        
    except Exception as e:
        print(f"❌ Error logging in user: {e}")
        traceback.print_exc()
        if conn:
            conn.rollback()
        return {"success": False, "message": "Login failed"}
    finally:
        if conn:
            conn.close()

def get_user_by_email(email: str) -> dict:
    """Get user information by email address."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, username, email, password_hash, full_name, role, is_active, last_login, created_at 
                FROM users 
                WHERE email = %s AND is_active = TRUE
                """,
                (email,)
            )
            user_data = cur.fetchone()
            
            if not user_data:
                return None
            
            return {
                "user_id": str(user_data[0]),
                "username": user_data[1],
                "email": user_data[2],
                "password_hash": user_data[3],
                "full_name": user_data[4],
                "role": user_data[5],
                "is_active": user_data[6],
                "last_login": user_data[7].isoformat() if user_data[7] else None,
                "created_at": user_data[8].isoformat()
            }
            
    except Exception as e:
        print(f"❌ Error getting user by email: {e}")
        return None
    finally:
        if conn:
            conn.close()

def get_user_by_id(user_id: str) -> dict:
    """Get user information by user ID."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, username, email, full_name, role, is_active, last_login, created_at 
                FROM users 
                WHERE user_id = %s AND is_active = TRUE
                """,
                (user_id,)
            )
            user_data = cur.fetchone()
            
            if not user_data:
                return {"success": False, "message": "User not found"}
            
            return {
                "success": True,
                "user": {
                    "user_id": str(user_data[0]),
                    "username": user_data[1],
                    "email": user_data[2],
                    "full_name": user_data[3],
                    "role": user_data[4],
                    "is_active": user_data[5],
                    "last_login": user_data[6].isoformat() if user_data[6] else None,
                    "created_at": user_data[7].isoformat()
                }
            }
            
    except Exception as e:
        print(f"❌ Error getting user: {e}")
        return {"success": False, "message": "Failed to get user"}
    finally:
        if conn:
            conn.close()

def update_user_profile(user_id: str, full_name: str = None, email: str = None) -> dict:
    """Update user profile information."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            updates = []
            params = []
            
            if full_name is not None:
                updates.append("full_name = %s")
                params.append(full_name)
            
            if email is not None:
                # Check if email already exists for another user
                cur.execute(
                    "SELECT user_id FROM users WHERE email = %s AND user_id != %s",
                    (email, user_id)
                )
                if cur.fetchone():
                    return {"success": False, "message": "Email already exists"}
                
                updates.append("email = %s")
                params.append(email)
            
            if not updates:
                return {"success": False, "message": "No updates provided"}
            
            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(user_id)
            
            query = f"UPDATE users SET {', '.join(updates)} WHERE user_id = %s RETURNING username, email, full_name"
            cur.execute(query, params)
            
            updated_user = cur.fetchone()
            if not updated_user:
                return {"success": False, "message": "User not found"}
            
        conn.commit()
        
        return {
            "success": True,
            "message": "Profile updated successfully",
            "user": {
                "user_id": user_id,
                "username": updated_user[0],
                "email": updated_user[1],
                "full_name": updated_user[2]
            }
        }
        
    except Exception as e:
        print(f"❌ Error updating user profile: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to update profile"}
    finally:
        if conn:
            conn.close()

def change_password(user_id: str, current_password: str, new_password: str) -> dict:
    """Change user password."""
    conn = None
    try:
        if len(new_password) < 6:
            return {"success": False, "message": "New password must be at least 6 characters long"}
        
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Get current password hash
            cur.execute(
                "SELECT password_hash FROM users WHERE user_id = %s",
                (user_id,)
            )
            user_data = cur.fetchone()
            
            if not user_data:
                return {"success": False, "message": "User not found"}
            
            # Verify current password
            if not verify_password(current_password, user_data[0]):
                return {"success": False, "message": "Current password is incorrect"}
            
            # Hash new password and update
            new_password_hash = hash_password(new_password)
            cur.execute(
                "UPDATE users SET password_hash = %s, updated_at = CURRENT_TIMESTAMP WHERE user_id = %s",
                (new_password_hash, user_id)
            )
            
        conn.commit()
        
        return {"success": True, "message": "Password changed successfully"}
        
    except Exception as e:
        print(f"❌ Error changing password: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to change password"}
    finally:
        if conn:
            conn.close()

def get_all_users(limit: int = 50, offset: int = 0) -> dict:
    """Get all users (admin only function)."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Get total count
            cur.execute("SELECT COUNT(*) FROM users WHERE is_active = TRUE")
            total_count = cur.fetchone()[0]
            
            # Get users with pagination
            cur.execute(
                """
                SELECT user_id, username, email, full_name, role, last_login, created_at 
                FROM users 
                WHERE is_active = TRUE 
                ORDER BY created_at DESC 
                LIMIT %s OFFSET %s
                """,
                (limit, offset)
            )
            users_data = cur.fetchall()
            
            users = []
            for user in users_data:
                users.append({
                    "user_id": str(user[0]),
                    "username": user[1],
                    "email": user[2],
                    "full_name": user[3],
                    "role": user[4],
                    "last_login": user[5].isoformat() if user[5] else None,
                    "created_at": user[6].isoformat()
                })
            
            return {
                "success": True,
                "users": users,
                "total_count": total_count,
                "limit": limit,
                "offset": offset
            }
            
    except Exception as e:
        print(f"❌ Error getting all users: {e}")
        return {"success": False, "message": "Failed to get users"}
    finally:
        if conn:
            conn.close()

def update_user_role(user_id: str, new_role: str) -> dict:
    """Update user role (admin only function)."""
    conn = None
    try:
        if new_role not in ['user', 'admin']:
            return {"success": False, "message": "Invalid role"}
        
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE users 
                SET role = %s, updated_at = CURRENT_TIMESTAMP 
                WHERE user_id = %s AND is_active = TRUE
                RETURNING username, role
                """,
                (new_role, user_id)
            )
            
            updated_user = cur.fetchone()
            if not updated_user:
                return {"success": False, "message": "User not found"}
            
        conn.commit()
        
        return {
            "success": True,
            "message": f"User role updated to {new_role}",
            "user": {
                "user_id": user_id,
                "username": updated_user[0],
                "role": updated_user[1]
            }
        }
        
    except Exception as e:
        print(f"❌ Error updating user role: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to update user role"}
    finally:
        if conn:
            conn.close()

def admin_create_user(username: str, email: str, password: str, full_name: str = None, role: str = 'user') -> dict:
    """Create a new user (admin only function)."""
    conn = None
    try:
        # Validate input
        if not username or not email or not password:
            return {"success": False, "message": "Username, email, and password are required"}
        
        if len(password) < 6:
            return {"success": False, "message": "Password must be at least 6 characters long"}
        
        if role not in ['user', 'admin']:
            role = 'user'  # Default to user if invalid role
        
        # Hash password
        password_hash = hash_password(password)
        
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if username or email already exists
            cur.execute(
                "SELECT username, email FROM users WHERE username = %s OR email = %s",
                (username, email)
            )
            existing = cur.fetchone()
            
            if existing:
                if existing[0] == username:
                    return {"success": False, "message": "Username already exists"}
                else:
                    return {"success": False, "message": "Email already exists"}
            
            # Insert new user
            cur.execute(
                """
                INSERT INTO users (username, email, password_hash, full_name, role) 
                VALUES (%s, %s, %s, %s, %s) 
                RETURNING user_id, username, email, full_name, role, is_active, created_at;
                """,
                (username, email, password_hash, full_name, role)
            )
            user_data = cur.fetchone()
            
        conn.commit()
        
        return {
            "success": True,
            "message": "User created successfully",
            "user": {
                "user_id": str(user_data[0]),
                "username": user_data[1],
                "email": user_data[2],
                "full_name": user_data[3],
                "role": user_data[4],
                "is_active": user_data[5],
                "created_at": user_data[6].isoformat()
            }
        }
        
    except Exception as e:
        print(f"❌ Error creating user: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to create user"}
    finally:
        if conn:
            conn.close()

def admin_get_user_by_id(user_id: str) -> dict:
    """Get user information by user ID (admin only - includes inactive users)."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, username, email, full_name, role, is_active, last_login, created_at, updated_at
                FROM users 
                WHERE user_id = %s
                """,
                (user_id,)
            )
            user_data = cur.fetchone()
            
            if not user_data:
                return {"success": False, "message": "User not found"}
            
            return {
                "success": True,
                "user": {
                    "user_id": str(user_data[0]),
                    "username": user_data[1],
                    "email": user_data[2],
                    "full_name": user_data[3],
                    "role": user_data[4],
                    "is_active": user_data[5],
                    "last_login": user_data[6].isoformat() if user_data[6] else None,
                    "created_at": user_data[7].isoformat(),
                    "updated_at": user_data[8].isoformat() if user_data[8] else None
                }
            }
            
    except Exception as e:
        print(f"❌ Error getting user: {e}")
        return {"success": False, "message": "Failed to get user"}
    finally:
        if conn:
            conn.close()

def admin_update_user(user_id: str, username: str = None, email: str = None, full_name: str = None, role: str = None) -> dict:
    """Update user information (admin only function)."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            updates = []
            params = []
            
            if username is not None:
                # Check if username already exists for another user
                cur.execute(
                    "SELECT user_id FROM users WHERE username = %s AND user_id != %s",
                    (username, user_id)
                )
                if cur.fetchone():
                    return {"success": False, "message": "Username already exists"}
                
                updates.append("username = %s")
                params.append(username)
            
            if email is not None:
                # Check if email already exists for another user
                cur.execute(
                    "SELECT user_id FROM users WHERE email = %s AND user_id != %s",
                    (email, user_id)
                )
                if cur.fetchone():
                    return {"success": False, "message": "Email already exists"}
                
                updates.append("email = %s")
                params.append(email)
            
            if full_name is not None:
                updates.append("full_name = %s")
                params.append(full_name)
            
            if role is not None:
                if role not in ['user', 'admin']:
                    return {"success": False, "message": "Invalid role"}
                updates.append("role = %s")
                params.append(role)
            
            if not updates:
                return {"success": False, "message": "No updates provided"}
            
            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(user_id)
            
            query = f"UPDATE users SET {', '.join(updates)} WHERE user_id = %s RETURNING username, email, full_name, role"
            cur.execute(query, params)
            
            updated_user = cur.fetchone()
            if not updated_user:
                return {"success": False, "message": "User not found"}
            
        conn.commit()
        
        return {
            "success": True,
            "message": "User updated successfully",
            "user": {
                "user_id": user_id,
                "username": updated_user[0],
                "email": updated_user[1],
                "full_name": updated_user[2],
                "role": updated_user[3]
            }
        }
        
    except Exception as e:
        print(f"❌ Error updating user: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to update user"}
    finally:
        if conn:
            conn.close()

def admin_delete_user(user_id: str, soft_delete: bool = True) -> dict:
    """Delete or deactivate user (admin only function)."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            if soft_delete:
                # Soft delete - just deactivate the user
                cur.execute(
                    """
                    UPDATE users 
                    SET is_active = FALSE, updated_at = CURRENT_TIMESTAMP 
                    WHERE user_id = %s AND is_active = TRUE
                    RETURNING username
                    """,
                    (user_id,)
                )
                message = "User deactivated successfully"
            else:
                # Hard delete - actually remove the user
                # First check if user exists
                cur.execute("SELECT username FROM users WHERE user_id = %s", (user_id,))
                user = cur.fetchone()
                if not user:
                    return {"success": False, "message": "User not found"}
                
                # Delete user completely
                cur.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
                message = "User deleted permanently"
            
            affected_user = cur.fetchone()
            if not affected_user:
                return {"success": False, "message": "User not found or already inactive"}
            
        conn.commit()
        
        return {
            "success": True,
            "message": message,
            "user_id": user_id
        }
        
    except Exception as e:
        print(f"❌ Error deleting user: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to delete user"}
    finally:
        if conn:
            conn.close()

def admin_toggle_user_status(user_id: str) -> dict:
    """Toggle user active status (admin only function)."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Get current status and toggle it
            cur.execute(
                """
                UPDATE users 
                SET is_active = NOT is_active, updated_at = CURRENT_TIMESTAMP 
                WHERE user_id = %s
                RETURNING username, is_active
                """,
                (user_id,)
            )
            
            updated_user = cur.fetchone()
            if not updated_user:
                return {"success": False, "message": "User not found"}
            
        conn.commit()
        
        status = "activated" if updated_user[1] else "deactivated"
        
        return {
            "success": True,
            "message": f"User {status} successfully",
            "user": {
                "user_id": user_id,
                "username": updated_user[0],
                "is_active": updated_user[1]
            }
        }
        
    except Exception as e:
        print(f"❌ Error toggling user status: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to toggle user status"}
    finally:
        if conn:
            conn.close()

def admin_reset_user_password(user_id: str, new_password: str = None) -> dict:
    """Reset user password (admin only function)."""
    import secrets
    import string
    
    conn = None
    try:
        # Generate random password if not provided
        if not new_password:
            alphabet = string.ascii_letters + string.digits
            new_password = ''.join(secrets.choice(alphabet) for _ in range(12))
        
        # Validate password length
        if len(new_password) < 6:
            return {"success": False, "message": "Password must be at least 6 characters long"}
        
        # Hash the new password
        password_hash = hash_password(new_password)
        
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE users 
                SET password_hash = %s, updated_at = CURRENT_TIMESTAMP 
                WHERE user_id = %s AND is_active = TRUE
                RETURNING username
                """,
                (password_hash, user_id)
            )
            
            updated_user = cur.fetchone()
            if not updated_user:
                return {"success": False, "message": "User not found or inactive"}
            
        conn.commit()
        
        return {
            "success": True,
            "message": "Password reset successfully",
            "user": {
                "user_id": user_id,
                "username": updated_user[0]
            },
            "new_password": new_password  # Return the new password for admin to share with user
        }
        
    except Exception as e:
        print(f"❌ Error resetting password: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to reset password"}
    finally:
        if conn:
            conn.close()