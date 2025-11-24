import asyncio
import os
import psycopg
import bcrypt
import jwt
import uuid
import secrets
import string
import httpx
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from urllib.parse import urlencode
from .mail import send_email
from app.core.config import settings

# JWT configuration
JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRATION = int(os.getenv("JWT_EXPIRATION", "1440"))  # Default 24 hours in minutes

# Google OAuth configuration
GOOGLE_WEB_CLIENT_ID = os.getenv("GOOGLE_WEB_CLIENT_ID")
GOOGLE_ANDROID_CLIENT_ID = os.getenv("GOOGLE_ANDROID_CLIENT_ID")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")  # Backward compatibility
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
BASE_NGROK_URL = os.getenv("BASE_NGROK_URL")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI")
GOOGLE_REDIRECT_URI_ANDROID = os.getenv("GOOGLE_REDIRECT_URI_ANDROID")
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"


def detect_client_type(redirect_uri: Optional[str] = None) -> tuple[str, str, str]:
    """
    Detect client type based on redirect URI and return appropriate client_id and default redirect_uri.
    
    Args:
        redirect_uri: The redirect URI to analyze
        
    Returns:
        Tuple of (client_type, client_id, default_redirect_uri) where client_type is 'android' or 'web'
    """
    if redirect_uri and (
        redirect_uri == GOOGLE_REDIRECT_URI_ANDROID
    ):
        # Mobile/Android client
        client_id = GOOGLE_WEB_CLIENT_ID
        if not client_id:
            raise ValueError("GOOGLE_ANDROID_CLIENT_ID is not configured for mobile authentication")
        default_redirect = GOOGLE_REDIRECT_URI_ANDROID
        return "android", client_id, default_redirect
    else:
        # Web client
        client_id = GOOGLE_WEB_CLIENT_ID
        if not client_id:
            # Fallback to legacy GOOGLE_CLIENT_ID for backward compatibility
            client_id = GOOGLE_CLIENT_ID
            if not client_id:
                raise ValueError("GOOGLE_WEB_CLIENT_ID or GOOGLE_CLIENT_ID is not configured")
        
        # Use ngrok URL if available, otherwise fallback to local
        if BASE_NGROK_URL:
            default_redirect = f"{BASE_NGROK_URL}/api/v1/auth/google/callback"
        else:
            default_redirect = GOOGLE_REDIRECT_URI
            return "web", client_id, default_redirect

    client_id = GOOGLE_WEB_CLIENT_ID
    return "web", client_id, default_redirect


class UserService:
    """
    Service for user-related operations.
    """
    
    def get_db_conn(self):
        """Get database connection."""
        try:
            return psycopg.connect(
                host=settings.DB_HOST,
                dbname=settings.DB_NAME,
                user=settings.DB_USER,
                password=settings.DB_PASS,
                port=settings.DB_PORT
            )
        except Exception as e:
            print(f"❌ Error connecting to DB: {e}")
            return None
    
    async def create_user_tables(self):
        """
        Users tables are already created in the database using db/create_user.py.
        This method is kept for compatibility but does not create tables anymore.
        """
        # Tables are already created externally
        print("ℹ️ User tables already exist in the database.")
        return {"success": True}
    
    async def register_user(self, username: str, email: str, password: str, full_name: Optional[str] = None):
        """Register a new user."""
        # Check if user already exists
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if username or email already exists
                cur.execute(
                    "SELECT username, email FROM users WHERE username = %s OR email = %s",
                    (username, email)
                )
                existing = cur.fetchone()
                
                if existing:
                    if existing[0] == username:
                        return {"success": False, "error": "Username already exists"}
                    elif existing[1] == email:
                        return {"success": False, "error": "Email already exists"}
                
                # Hash password
                hashed_pw = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
                
                # Insert new user
                cur.execute(
                    """
                    INSERT INTO users (username, email, password_hash, full_name)
                    VALUES (%s, %s, %s, %s)
                    RETURNING user_id, username, email, full_name, role, created_at
                    """,
                    (username, email, hashed_pw.decode('utf-8'), full_name)
                )
                
                user = cur.fetchone()
                conn.commit()
                
                # Generate JWT token
                token = self.create_access_token(
                    data={
                        "user_id": str(user[0]),
                        "username": user[1],
                        "role": user[4]
                    },
                    expires_delta=timedelta(hours=settings.JWT_EXPIRATION_HOURS)
                )
                
                return {
                    "success": True,
                    "message": "User registered successfully",
                    "user": {
                        "user_id": user[0],
                        "username": user[1],
                        "email": user[2],
                        "full_name": user[3],
                        "role": user[4],
                        "created_at": user[5]
                    },
                    "token": token
                }
                
        except Exception as e:
            print(f"❌ Error registering user: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def register_user_with_verification(
        self, 
        username: str, 
        email: str, 
        password: str, 
        full_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Register a new user and send email verification.
        User account will be created in pending state until email is verified.
        
        Args:
            username: Username
            email: Email address
            password: Plain text password
            full_name: User's full name
            
        Returns:
            Dict with success status and message
        """
        try:
            # Import here to avoid circular imports
            from app.services.email_service import get_email_service
            import secrets
            import hashlib
            
            email_service = get_email_service()
            
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            try:
                with conn.cursor() as cur:
                    # Check if username or email already exists
                    cur.execute("""
                        SELECT username, email, email_verified 
                        FROM users 
                        WHERE username = %s OR email = %s
                    """, (username, email))
                    existing_user = cur.fetchone()
                    
                    if existing_user:
                        if existing_user[0] == username:
                            return {
                                "success": False,
                                "error": "Tên đăng nhập đã tồn tại"
                            }
                        elif existing_user[1] == email:
                            if existing_user[2]:  # email_verified = True
                                return {
                                    "success": False,
                                    "error": "Email đã được sử dụng"
                                }
                            else:
                                # Email exists but not verified, update the existing record
                                return await self._update_pending_registration(
                                    email, username, password, full_name, email_service, conn
                                )
                    
                    # Generate verification token
                    verification_token = self._generate_verification_token()
                    
                    # Hash password
                    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                    
                    # Calculate expiration time (24 hours from now)
                    expires_at = datetime.now() + timedelta(hours=24)
                    
                    # Insert new user with email_verified = False
                    cur.execute("""
                        INSERT INTO users (
                            username, email, password_hash, full_name,
                            email_verified, email_verification_token,
                            email_verification_sent_at, email_verification_expires_at,
                            created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        username, email, hashed_password, full_name,
                        False, verification_token,
                        datetime.now(), expires_at,
                        datetime.now(), datetime.now()
                    ))
                    
                    conn.commit()
                    
                    # Send verification email
                    email_result = await email_service.send_verification_email(
                        to_email=email,
                        verification_token=verification_token,
                        username=username
                    )
                    
                    if not email_result["success"]:
                        print(f"Failed to send verification email: {email_result.get('error')}")
                    
                    return {
                        "success": True,
                        "message": "Đăng ký thành công! Vui lòng kiểm tra email để xác nhận tài khoản.",
                        "email": email,
                        "verification_sent": email_result["success"],
                        "note": "Tài khoản sẽ được kích hoạt sau khi xác nhận email"
                    }
                    
            except Exception as e:
                conn.rollback()
                raise e
            finally:
                conn.close()
                
        except Exception as e:
            print(f"❌ Error in register_user_with_verification: {str(e)}")
            return {
                "success": False,
                "error": f"Đăng ký thất bại: {str(e)}"
            }
    
    async def verify_email(self, verification_token: str) -> Dict[str, Any]:
        """
        Verify email address using verification token.
        
        Args:
            verification_token: Email verification token
            
        Returns:
            Dict with success status and user data
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            try:
                with conn.cursor() as cur:
                    # Find user with this verification token
                    cur.execute("""
                        SELECT user_id, username, email, email_verified, 
                               email_verification_expires_at
                        FROM users 
                        WHERE email_verification_token = %s
                    """, (verification_token,))
                    
                    user = cur.fetchone()
                    
                    if not user:
                        return {
                            "success": False,
                            "error": "Token xác nhận không hợp lệ"
                        }
                    
                    user_id, username, email, email_verified, expires_at = user
                    
                    # Check if already verified
                    if email_verified:
                        return {
                            "success": False,
                            "error": "Email đã được xác nhận trước đó"
                        }
                    
                    # Check if token has expired
                    if datetime.now() > expires_at:
                        return {
                            "success": False,
                            "error": "Token xác nhận đã hết hạn. Vui lòng yêu cầu gửi lại email xác nhận."
                        }
                    
                    # Update user as verified
                    cur.execute("""
                        UPDATE users 
                        SET email_verified = TRUE,
                            email_verification_token = NULL,
                            email_verification_sent_at = NULL,
                            email_verification_expires_at = NULL,
                            updated_at = %s
                        WHERE user_id = %s
                    """, (datetime.now(), user_id))
                    
                    conn.commit()
                    
                    return {
                        "success": True,
                        "message": "Email đã được xác nhận thành công! Tài khoản của bạn đã được kích hoạt.",
                        "user": {
                            "user_id": user_id,
                            "username": username,
                            "email": email,
                            "email_verified": True
                        }
                    }
                    
            except Exception as e:
                conn.rollback()
                raise e
            finally:
                conn.close()
                
        except Exception as e:
            print(f"❌ Error in verify_email: {str(e)}")
            return {
                "success": False,
                "error": f"Xác nhận email thất bại: {str(e)}"
            }
    
    async def resend_verification_email(self, email: str) -> Dict[str, Any]:
        """
        Resend email verification for unverified accounts.
        
        Args:
            email: User's email address
            
        Returns:
            Dict with success status and message
        """
        try:
            # Import here to avoid circular imports
            from app.services.email_service import get_email_service
            
            email_service = get_email_service()
            
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            try:
                with conn.cursor() as cur:
                    # Find user with this email
                    cur.execute("""
                        SELECT user_id, username, email_verified
                        FROM users 
                        WHERE email = %s
                    """, (email,))
                    
                    user = cur.fetchone()
                    
                    if not user:
                        return {
                            "success": False,
                            "error": "Email không tồn tại trong hệ thống"
                        }
                    
                    user_id, username, email_verified = user
                    
                    # Check if already verified
                    if email_verified:
                        return {
                            "success": False,
                            "error": "Email đã được xác nhận. Không cần gửi lại."
                        }
                    
                    # Generate new verification token
                    verification_token = self._generate_verification_token()
                    expires_at = datetime.now() + timedelta(hours=24)
                    
                    # Update user with new token
                    cur.execute("""
                        UPDATE users 
                        SET email_verification_token = %s,
                            email_verification_sent_at = %s,
                            email_verification_expires_at = %s,
                            updated_at = %s
                        WHERE user_id = %s
                    """, (
                        verification_token, datetime.now(), 
                        expires_at, datetime.now(), user_id
                    ))
                    
                    conn.commit()
                    
                    # Send verification email
                    email_result = await email_service.send_verification_email(
                        to_email=email,
                        verification_token=verification_token,
                        username=username
                    )
                    
                    if not email_result["success"]:
                        return {
                            "success": False,
                            "error": "Không thể gửi email xác nhận. Vui lòng thử lại sau."
                        }
                    
                    return {
                        "success": True,
                        "message": "Email xác nhận đã được gửi lại. Vui lòng kiểm tra hộp thư của bạn.",
                        "email": email
                    }
                    
            except Exception as e:
                conn.rollback()
                raise e
            finally:
                conn.close()
                
        except Exception as e:
            print(f"❌ Error in resend_verification_email: {str(e)}")
            return {
                "success": False,
                "error": f"Gửi lại email xác nhận thất bại: {str(e)}"
            }

    async def login_user(self, username: str, password: str):
        """Login a user."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get user by username including email verification status
                cur.execute(
                    """
                    SELECT user_id, username, password_hash, email, full_name, role, is_active, avatar_url, email_verified
                    FROM users
                    WHERE username = %s OR email = %s
                    """,
                    (username, username)
                )
                
                user = cur.fetchone()
                
                if not user:
                    return {"success": False, "error": "Invalid username or password"}
                
                # Check if user is active
                if not user[6]:
                    return {"success": False, "error": "User account is inactive"}
                
                # Verify password
                if not bcrypt.checkpw(password.encode('utf-8'), user[2].encode('utf-8')):
                    return {"success": False, "error": "Invalid username or password"}
                
                # Check if email is verified
                if not user[8]:  # email_verified = False
                    return {
                        "success": False, 
                        "error": "Vui lòng xác nhận email trước khi đăng nhập. Kiểm tra hộp thư của bạn.",
                        "email_verified": False,
                        "email": user[3]  # Return email so Frontend can show resend option
                    }
                
                # Update last login
                cur.execute(
                    "UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE user_id = %s",
                    (user[0],)
                )
                conn.commit()
                
                # Generate JWT token
                token = self.create_access_token(
                    data={
                        "user_id": str(user[0]),
                        "username": user[1],
                        "role": user[5]
                    }
                )
                
                return {
                    "success": True,
                    "message": "Login successful",
                    "user": {
                        "user_id": user[0],
                        "username": user[1],
                        "email": user[3],
                        "full_name": user[4],
                        "role": user[5],
                        "avatar_url": user[7],
                        "email_verified": user[8]
                    },
                    "token": token
                }
                
        except Exception as e:
            print(f"❌ Error logging in user: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def forgot_password(self, email: str):
        content = "Link reset password here "
        with open("assets/template.html", "r", encoding="utf-8") as f:
            content = f.read()
    
        # send_email
        """Handle forgot password by generating a reset token."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if user exists with this email
                cur.execute(
                    "SELECT user_id, username FROM users WHERE email = %s",
                    (email,)
                )
                
                user = cur.fetchone()
                
                if not user:
                    return {"success": False, "error": "Email not found"}
                
                user_id = user[0]
                
                # Generate a secure reset token
                reset_token = secrets.token_urlsafe(48)
                token_expiry = datetime.utcnow() + timedelta(hours=1)  # Token valid for 1 hour
                
                # Store the reset token and expiry in the database
                cur.execute(
                    """
                    INSERT INTO password_resets (user_id, reset_token, expires_at)
                    VALUES (%s, %s, %s)
                    """,
                    (user_id, reset_token, token_expiry)
                )
                
                conn.commit()
                content = content.replace("{{user_name}}", user[1])
                content = content.replace("{{reset_link}}", f"{os.environ['RESET_PASSWORD_URL']}?token={reset_token}")
                send_email(
                    to_email=email,
                    subject="Password Reset Request",
                    body=content
                )
                return {
                    "success": True,
                    "message": "Password reset token generated",
                    "reset_token": reset_token
                }
        

        except Exception as e:
            print(f"❌ Error in forgot password: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def reset_password(self, reset_token: str, new_password: str):
        """Reset password using reset token."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if reset token is valid and not expired
                cur.execute(
                    """
                    SELECT pr.user_id, pr.expires_at, u.username 
                    FROM password_resets pr
                    JOIN users u ON pr.user_id = u.user_id
                    WHERE pr.reset_token = %s AND pr.expires_at > %s
                    """,
                    (reset_token, datetime.utcnow())
                )
                
                reset_record = cur.fetchone()
                
                if not reset_record:
                    return {"success": False, "error": "Invalid or expired reset token"}
                
                user_id = reset_record[0]
                username = reset_record[2]
                
                # Hash the new password
                hashed_password = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
                
                # Update user's password
                cur.execute(
                    "UPDATE users SET password_hash = %s WHERE user_id = %s",
                    (hashed_password.decode('utf-8'), user_id)
                )
                
                # Delete the used reset token
                cur.execute(
                    "DELETE FROM password_resets WHERE reset_token = %s",
                    (reset_token,)
                )
                
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Password reset successfully"
                }
        
        except Exception as e:
            print(f"❌ Error in reset password: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
            
    async def get_user_by_id(self, user_id: str):
        """Get user by ID."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT user_id, username, email, full_name, role, is_active, 
                           last_login, created_at, updated_at, avatar_url
                    FROM users
                    WHERE user_id = %s
                    """,
                    (user_id,)
                )
                
                user = cur.fetchone()
                
                if not user:
                    return {"success": False, "error": "User not found"}
                
                return {
                    "success": True,
                    "user": {
                        "user_id": user[0],
                        "username": user[1],
                        "email": user[2],
                        "full_name": user[3],
                        "role": user[4],
                        "is_active": user[5],
                        "last_login": user[6],
                        "created_at": user[7],
                        "updated_at": user[8],
                        "avatar_url": user[9]
                    }
                }
                
        except Exception as e:
            print(f"❌ Error getting user: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def update_user_profile(self, user_id: str, data: Dict[str, Any]):
        """Update user profile."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if user exists
                cur.execute("SELECT user_id FROM users WHERE user_id = %s", (user_id,))
                if not cur.fetchone():
                    return {"success": False, "error": "User not found"}
                
                # Check if email is already taken
                if "email" in data:
                    cur.execute(
                        "SELECT user_id FROM users WHERE email = %s AND user_id != %s",
                        (data["email"], user_id)
                    )
                    if cur.fetchone():
                        return {"success": False, "error": "Email already in use"}
                
                # Build update query
                update_fields = []
                params = []
                
                if "full_name" in data:
                    update_fields.append("full_name = %s")
                    params.append(data["full_name"])
                
                if "email" in data:
                    update_fields.append("email = %s")
                    params.append(data["email"])
                
                if not update_fields:
                    return {"success": False, "error": "No fields to update"}
                
                # Add updated_at
                update_fields.append("updated_at = CURRENT_TIMESTAMP")
                
                # Add user_id for WHERE clause
                params.append(user_id)
                
                # Execute update
                query = f"""
                UPDATE users
                SET {", ".join(update_fields)}
                WHERE user_id = %s
                RETURNING user_id, username, email, full_name, role
                """
                
                cur.execute(query, params)
                updated_user = cur.fetchone()
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Profile updated successfully",
                    "user": {
                        "user_id": updated_user[0],
                        "username": updated_user[1],
                        "email": updated_user[2],
                        "full_name": updated_user[3],
                        "role": updated_user[4]
                    }
                }
                
        except Exception as e:
            print(f"❌ Error updating user profile: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def change_password(self, user_id: str, current_password: str, new_password: str):
        """Change user password."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get current password hash
                cur.execute(
                    "SELECT password_hash FROM users WHERE user_id = %s",
                    (user_id,)
                )
                
                result = cur.fetchone()
                if not result:
                    return {"success": False, "error": "User not found"}
                
                current_hash = result[0]
                
                # Verify current password
                if not bcrypt.checkpw(current_password.encode('utf-8'), current_hash.encode('utf-8')):
                    return {"success": False, "error": "Current password is incorrect"}
                
                # Hash new password
                new_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
                
                # Update password
                cur.execute(
                    """
                    UPDATE users
                    SET password_hash = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = %s
                    """,
                    (new_hash.decode('utf-8'), user_id)
                )
                
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Password changed successfully"
                }
                
        except Exception as e:
            print(f"❌ Error changing password: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def update_avatar(self, user_id: str, avatar_url: str):
        """
        Update user's avatar URL.
        
        Args:
            user_id: User ID to update
            avatar_url: New avatar URL
            
        Returns:
            Dictionary with success status and message
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if user exists and get current avatar
                cur.execute("SELECT user_id, avatar_url FROM users WHERE user_id = %s", (user_id,))
                user_data = cur.fetchone()
                if not user_data:
                    return {"success": False, "error": "User not found"}
                
                # Keep track of old avatar for possible deletion
                old_avatar_url = user_data[1]
                
                # Update avatar
                cur.execute(
                    """
                    UPDATE users
                    SET avatar_url = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = %s
                    RETURNING user_id, username, avatar_url
                    """,
                    (avatar_url, user_id)
                )
                
                updated_user = cur.fetchone()
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Avatar updated successfully",
                    "user": {
                        "user_id": updated_user[0],
                        "username": updated_user[1],
                        "avatar_url": updated_user[2]
                    },
                    "old_avatar_url": old_avatar_url
                }
                
        except Exception as e:
            print(f"❌ Error updating avatar: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    def create_access_token(self, data: dict, expires_delta: Optional[timedelta] = None):
        """Create a JWT access token."""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=JWT_EXPIRATION)
        
        to_encode.update({"exp": expire.timestamp()})
        encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
        return encoded_jwt
    
    async def verify_jwt_token(self, token: str):
        """Verify a JWT token."""
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            return payload
        except jwt.PyJWTError:
            return None
    
    # =============== GOOGLE OAUTH FUNCTIONS ===============
    
    def get_google_auth_url(self, state: Optional[str] = None, redirect_uri: Optional[str] = None) -> str:
        """
        Generate Google OAuth authorization URL.
        
        Args:
            state: Optional state parameter for CSRF protection
            redirect_uri: Optional custom redirect URI (defaults to auto-detected URL)
            
        Returns:
            Authorization URL string
        """
        # Detect client type and get appropriate client_id and default redirect_uri
        client_type, client_id, default_redirect = detect_client_type(redirect_uri)
        print(f"🔐 Generating Google auth URL using {client_type} client: {client_id[:20]}...")
        
        # Use custom redirect_uri if provided, otherwise use auto-detected default
        final_redirect_uri = redirect_uri or default_redirect 
        
        print(f"🔗 Redirect URI: {final_redirect_uri}, {redirect_uri}, {default_redirect}"     )
        
        params = {
            "client_id": client_id,
            "redirect_uri": final_redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "prompt": "consent"
        }
        
        if state:
            params["state"] = state
        
        print(f"🔐 Using {client_type} client for OAuth: {client_id[:20]}...")
        print(f"🔗 Redirect URI: {final_redirect_uri}")
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"
    
    async def exchange_google_code(self, code: str, redirect_uri: Optional[str] = None) -> Dict[str, Any]:
        """
        Exchange Google authorization code for access token.
        
        Args:
            code: Authorization code from Google
            redirect_uri: Optional custom redirect URI (must match the one used in auth URL)
            
        Returns:
            Dictionary containing access token and token type
        """
        try:
            # Detect client type and get appropriate client_id and default redirect_uri
            client_type, client_id, default_redirect = detect_client_type(redirect_uri)
            
            if not GOOGLE_CLIENT_SECRET:
                return {"success": False, "error": "GOOGLE_CLIENT_SECRET is not configured"}
            
            # Use custom redirect_uri if provided, otherwise use auto-detected default
            final_redirect_uri = redirect_uri or default_redirect
            
            token_data = {
                "code": code,
                "client_id": client_id,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uri": final_redirect_uri,
                "grant_type": "authorization_code"
            }
            
            print(f"🔐 Exchanging code using {client_type} client: {client_id[:20]}...")
            print(f"🔗 Using redirect URI: {final_redirect_uri}")
        except ValueError as e:
            return {"success": False, "error": str(e)}
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(GOOGLE_TOKEN_URL, data=token_data)
                
                if response.status_code != 200:
                    print(f"❌ Google token exchange failed: {response.text}")
                    return {"success": False, "error": "Failed to exchange authorization code"}
                
                tokens = response.json()
                return {"success": True, "tokens": tokens}
        
        except Exception as e:
            print(f"❌ Error exchanging Google code: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_google_user_info(self, access_token: str) -> Dict[str, Any]:
        """
        Fetch user information from Google.
        
        Args:
            access_token: Google access token
            
        Returns:
            Dictionary containing user information
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    GOOGLE_USERINFO_URL,
                    headers={"Authorization": f"Bearer {access_token}"}
                )
                
                if response.status_code != 200:
                    print(f"❌ Failed to fetch Google user info: {response.text}")
                    return {"success": False, "error": "Failed to fetch user information"}
                
                user_info = response.json()
                return {"success": True, "user_info": user_info}
        
        except Exception as e:
            print(f"❌ Error fetching Google user info: {e}")
            return {"success": False, "error": str(e)}
    
    async def oauth_login_or_register(self, provider: str, provider_id: str, email: str, 
                                     full_name: Optional[str] = None, 
                                     avatar_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Login or register a user via OAuth provider.
        
        Args:
            provider: OAuth provider name (e.g., 'google')
            provider_id: Unique user ID from the OAuth provider
            email: User's email
            full_name: User's full name (optional)
            avatar_url: User's avatar URL (optional)
            
        Returns:
            Dictionary with success status, user info, and JWT token
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if user exists with this provider and provider_id
                cur.execute(
                    """
                    SELECT user_id, username, email, full_name, role, avatar_url, is_active, provider
                    FROM users
                    WHERE provider = %s AND provider_id = %s
                    """,
                    (provider, provider_id)
                )
                
                existing_user = cur.fetchone()
                is_new_user = False
                
                if existing_user:
                    # User exists, perform login
                    if not existing_user[6]:  # Check is_active
                        return {"success": False, "error": "Account is deactivated"}
                    
                    # Update last login
                    cur.execute(
                        """
                        UPDATE users 
                        SET last_login = CURRENT_TIMESTAMP,
                            avatar_url = COALESCE(%s, avatar_url)
                        WHERE user_id = %s
                        """,
                        (avatar_url, existing_user[0])
                    )
                    conn.commit()
                    
                    user_data = {
                        "user_id": str(existing_user[0]),
                        "username": existing_user[1],
                        "email": existing_user[2],
                        "full_name": existing_user[3],
                        "role": existing_user[4],
                        "avatar_url": avatar_url or existing_user[5]
                    }
                
                else:
                    # Check if email already exists with different provider
                    cur.execute(
                        """
                        SELECT user_id, provider
                        FROM users
                        WHERE email = %s
                        """,
                        (email,)
                    )
                    
                    email_exists = cur.fetchone()
                    if email_exists:
                        return {
                            "success": False, 
                            "error": f"Email already registered with {email_exists[1]} provider"
                        }
                    
                    # Generate unique username from email
                    base_username = email.split('@')[0]
                    username = base_username
                    counter = 1
                    
                    while True:
                        cur.execute(
                            "SELECT user_id FROM users WHERE username = %s",
                            (username,)
                        )
                        if not cur.fetchone():
                            break
                        username = f"{base_username}{counter}"
                        counter += 1
                    
                    # Create new user
                    # For OAuth users, we set a random password hash they can't use
                    random_password = secrets.token_urlsafe(32)
                    hashed_pw = bcrypt.hashpw(random_password.encode('utf-8'), bcrypt.gensalt())
                    
                    cur.execute(
                        """
                        INSERT INTO users 
                        (username, email, password_hash, full_name, provider, provider_id, avatar_url, last_login)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                        RETURNING user_id, username, email, full_name, role, avatar_url
                        """,
                        (username, email, hashed_pw.decode('utf-8'), full_name, provider, provider_id, avatar_url)
                    )
                    
                    new_user = cur.fetchone()
                    conn.commit()
                    is_new_user = True
                    
                    user_data = {
                        "user_id": str(new_user[0]),
                        "username": new_user[1],
                        "email": new_user[2],
                        "full_name": new_user[3],
                        "role": new_user[4],
                        "avatar_url": new_user[5]
                    }
                
                # Generate JWT token
                token = self.create_access_token(
                    data={
                        "user_id": user_data["user_id"],
                        "username": user_data["username"],
                        "role": user_data["role"]
                    }
                )
                
                return {
                    "success": True,
                    "message": "User registered successfully" if is_new_user else "Login successful",
                    "user": user_data,
                    "access_token": token,
                    "token_type": "bearer",
                    "is_new_user": is_new_user
                }
        
        except Exception as e:
            print(f"❌ Error in OAuth login/register: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def google_oauth_callback(self, code: str, redirect_uri: Optional[str] = None) -> Dict[str, Any]:
        """
        Handle Google OAuth callback.
        
        Args:
            code: Authorization code from Google
            redirect_uri: Optional custom redirect URI (must match the one used in auth URL)
            
        Returns:
            Dictionary with success status, user info, and JWT token
        """
        # Exchange code for tokens with matching redirect_uri
        token_result = await self.exchange_google_code(code, redirect_uri=redirect_uri)
        if not token_result["success"]:
            return token_result
        
        access_token = token_result["tokens"]["access_token"]
        
        # Get user info from Google
        user_info_result = await self.get_google_user_info(access_token)
        if not user_info_result["success"]:
            return user_info_result
        
        user_info = user_info_result["user_info"]
        
        # Login or register the user
        return await self.oauth_login_or_register(
            provider="google",
            provider_id=user_info["id"],
            email=user_info["email"],
            full_name=user_info.get("name"),
            avatar_url=user_info.get("picture")
        )
    
    async def _update_pending_registration(
        self, 
        email: str, 
        username: str, 
        password: str, 
        full_name: Optional[str],
        email_service,
        conn
    ) -> Dict[str, Any]:
        """
        Update existing pending registration with new data.
        """
        try:
            with conn.cursor() as cur:
                # Generate new verification token
                verification_token = self._generate_verification_token()
                hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                expires_at = datetime.now() + timedelta(hours=24)
                
                # Update existing record
                cur.execute("""
                    UPDATE users 
                    SET username = %s, password_hash = %s, full_name = %s,
                        email_verification_token = %s,
                        email_verification_sent_at = %s,
                        email_verification_expires_at = %s,
                        updated_at = %s
                    WHERE email = %s AND email_verified = FALSE
                """, (
                    username, hashed_password, full_name,
                    verification_token, datetime.now(), 
                    expires_at, datetime.now(), email
                ))
                
                conn.commit()
                
                # Send verification email
                email_result = await email_service.send_verification_email(
                    to_email=email,
                    verification_token=verification_token,
                    username=username
                )
                
                return {
                    "success": True,
                    "message": "Đăng ký đã được cập nhật! Vui lòng kiểm tra email để xác nhận tài khoản.",
                    "email": email,
                    "verification_sent": email_result["success"]
                }
                
        except Exception as e:
            print(f"❌ Error in _update_pending_registration: {str(e)}")
            conn.rollback()
            raise e
    
    def _generate_verification_token(self) -> str:
        """
        Generate a secure verification token.
        
        Returns:
            Verification token string
        """
        import secrets
        import hashlib
        
        # Generate random bytes
        random_bytes = secrets.token_bytes(32)
        
        # Add timestamp for uniqueness
        timestamp = str(datetime.now().timestamp()).encode()
        
        # Create hash
        token_hash = hashlib.sha256(random_bytes + timestamp).hexdigest()
        
        return token_hash

    # =============== EMAIL VERIFICATION FUNCTIONS ===============
    
    async def register_user_with_verification(
        self, 
        username: str, 
        email: str, 
        password: str, 
        full_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Register a new user and send email verification.
        User account will be created in pending state until email is verified.
        
        Args:
            username: Username
            email: Email address
            password: Plain text password
            full_name: User's full name
            
        Returns:
            Dict with success status and message
        """
        try:
            # Import here to avoid circular imports
            from app.services.email_service import get_email_service
            import secrets
            import hashlib
            
            email_service = get_email_service()
            
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            try:
                with conn.cursor() as cur:
                    # Check if username or email already exists
                    cur.execute("""
                        SELECT username, email, email_verified 
                        FROM users 
                        WHERE username = %s OR email = %s
                    """, (username, email))
                    existing_user = cur.fetchone()
                    
                    if existing_user:
                        if existing_user[0] == username:
                            return {
                                "success": False,
                                "error": "Tên đăng nhập đã tồn tại"
                            }
                        elif existing_user[1] == email:
                            if existing_user[2]:  # email_verified = True
                                return {
                                    "success": False,
                                    "error": "Email đã được sử dụng"
                                }
                            else:
                                # Email exists but not verified, update the existing record
                                return await self._update_pending_registration(
                                    email, username, password, full_name, email_service, conn
                                )
                    
                    # Generate verification token
                    verification_token = self._generate_verification_token()
                    
                    # Hash password
                    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                    
                    # Calculate expiration time (24 hours from now)
                    expires_at = datetime.now() + timedelta(hours=24)
                    
                    # Insert new user with email_verified = False
                    cur.execute("""
                        INSERT INTO users (
                            username, email, password_hash, full_name,
                            email_verified, email_verification_token,
                            email_verification_sent_at, email_verification_expires_at,
                            created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        username, email, hashed_password, full_name,
                        False, verification_token,
                        datetime.now(), expires_at,
                        datetime.now(), datetime.now()
                    ))
                    
                    conn.commit()
                    
                    # Send verification email
                    email_result = await email_service.send_verification_email(
                        to_email=email,
                        verification_token=verification_token,
                        username=username
                    )
                    
                    if not email_result["success"]:
                        print(f"Failed to send verification email: {email_result.get('error')}")
                    
                    return {
                        "success": True,
                        "message": "Đăng ký thành công! Vui lòng kiểm tra email để xác nhận tài khoản.",
                        "email": email,
                        "verification_sent": email_result["success"],
                        "note": "Tài khoản sẽ được kích hoạt sau khi xác nhận email"
                    }
                    
            except Exception as e:
                conn.rollback()
                raise e
            finally:
                conn.close()
                
        except Exception as e:
            print(f"❌ Error in register_user_with_verification: {str(e)}")
            return {
                "success": False,
                "error": f"Đăng ký thất bại: {str(e)}"
            }
    
    async def verify_email(self, verification_token: str) -> Dict[str, Any]:
        """
        Verify email address using verification token.
        
        Args:
            verification_token: Email verification token
            
        Returns:
            Dict with success status and user data
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            try:
                with conn.cursor() as cur:
                    # Find user with this verification token
                    cur.execute("""
                        SELECT user_id, username, email, email_verified, 
                               email_verification_expires_at
                        FROM users 
                        WHERE email_verification_token = %s
                    """, (verification_token,))
                    
                    user = cur.fetchone()
                    
                    if not user:
                        return {
                            "success": False,
                            "error": "Token xác nhận không hợp lệ"
                        }
                    
                    user_id, username, email, email_verified, expires_at = user
                    
                    # Check if already verified
                    if email_verified:
                        return {
                            "success": False,
                            "error": "Email đã được xác nhận trước đó"
                        }
                    
                    # Check if token has expired
                    if datetime.now() > expires_at:
                        return {
                            "success": False,
                            "error": "Token xác nhận đã hết hạn. Vui lòng yêu cầu gửi lại email xác nhận."
                        }
                    
                    # Update user as verified
                    cur.execute("""
                        UPDATE users 
                        SET email_verified = TRUE,
                            email_verification_token = NULL,
                            email_verification_sent_at = NULL,
                            email_verification_expires_at = NULL,
                            updated_at = %s
                        WHERE user_id = %s
                    """, (datetime.now(), user_id))
                    
                    conn.commit()
                    
                    return {
                        "success": True,
                        "message": "Email đã được xác nhận thành công! Tài khoản của bạn đã được kích hoạt.",
                        "user": {
                            "user_id": user_id,
                            "username": username,
                            "email": email,
                            "email_verified": True
                        }
                    }
                    
            except Exception as e:
                conn.rollback()
                raise e
            finally:
                conn.close()
                
        except Exception as e:
            print(f"❌ Error in verify_email: {str(e)}")
            return {
                "success": False,
                "error": f"Xác nhận email thất bại: {str(e)}"
            }
    
    async def resend_verification_email(self, email: str) -> Dict[str, Any]:
        """
        Resend email verification for unverified accounts.
        
        Args:
            email: User's email address
            
        Returns:
            Dict with success status and message
        """
        try:
            # Import here to avoid circular imports
            from app.services.email_service import get_email_service
            
            email_service = get_email_service()
            
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            try:
                with conn.cursor() as cur:
                    # Find user with this email
                    cur.execute("""
                        SELECT user_id, username, email_verified
                        FROM users 
                        WHERE email = %s
                    """, (email,))
                    
                    user = cur.fetchone()
                    
                    if not user:
                        return {
                            "success": False,
                            "error": "Email không tồn tại trong hệ thống"
                        }
                    
                    user_id, username, email_verified = user
                    
                    # Check if already verified
                    if email_verified:
                        return {
                            "success": False,
                            "error": "Email đã được xác nhận. Không cần gửi lại."
                        }
                    
                    # Generate new verification token
                    verification_token = self._generate_verification_token()
                    expires_at = datetime.now() + timedelta(hours=24)
                    
                    # Update user with new token
                    cur.execute("""
                        UPDATE users 
                        SET email_verification_token = %s,
                            email_verification_sent_at = %s,
                            email_verification_expires_at = %s,
                            updated_at = %s
                        WHERE user_id = %s
                    """, (
                        verification_token, datetime.now(), 
                        expires_at, datetime.now(), user_id
                    ))
                    
                    conn.commit()
                    
                    # Send verification email
                    email_result = await email_service.send_verification_email(
                        to_email=email,
                        verification_token=verification_token,
                        username=username
                    )
                    
                    if not email_result["success"]:
                        return {
                            "success": False,
                            "error": "Không thể gửi email xác nhận. Vui lòng thử lại sau."
                        }
                    
                    return {
                        "success": True,
                        "message": "Email xác nhận đã được gửi lại. Vui lòng kiểm tra hộp thư của bạn.",
                        "email": email
                    }
                    
            except Exception as e:
                conn.rollback()
                raise e
            finally:
                conn.close()
                
        except Exception as e:
            print(f"❌ Error in resend_verification_email: {str(e)}")
            return {
                "success": False,
                "error": f"Gửi lại email xác nhận thất bại: {str(e)}"
            }

    async def _update_pending_registration(
        self, 
        email: str, 
        username: str, 
        password: str, 
        full_name: Optional[str],
        email_service,
        conn
    ) -> Dict[str, Any]:
        """
        Update existing pending registration with new data.
        """
        try:
            with conn.cursor() as cur:
                # Generate new verification token
                verification_token = self._generate_verification_token()
                hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                expires_at = datetime.now() + timedelta(hours=24)
                
                # Update existing record
                cur.execute("""
                    UPDATE users 
                    SET username = %s, password_hash = %s, full_name = %s,
                        email_verification_token = %s,
                        email_verification_sent_at = %s,
                        email_verification_expires_at = %s,
                        updated_at = %s
                    WHERE email = %s AND email_verified = FALSE
                """, (
                    username, hashed_password, full_name,
                    verification_token, datetime.now(), 
                    expires_at, datetime.now(), email
                ))
                
                conn.commit()
                
                # Send verification email
                email_result = await email_service.send_verification_email(
                    to_email=email,
                    verification_token=verification_token,
                    username=username
                )
                
                return {
                    "success": True,
                    "message": "Đăng ký đã được cập nhật! Vui lòng kiểm tra email để xác nhận tài khoản.",
                    "email": email,
                    "verification_sent": email_result["success"]
                }
                
        except Exception as e:
            print(f"❌ Error in _update_pending_registration: {str(e)}")
            conn.rollback()
            raise e
    
    def _generate_verification_token(self) -> str:
        """
        Generate a secure verification token.
        
        Returns:
            Verification token string
        """
        import secrets
        import hashlib
        
        # Generate random bytes
        random_bytes = secrets.token_bytes(32)
        
        # Add timestamp for uniqueness
        timestamp = str(datetime.now().timestamp()).encode()
        
        # Create hash
        token_hash = hashlib.sha256(random_bytes + timestamp).hexdigest()
        
        return token_hash

    # =============== ADMIN FUNCTIONS ===============

    async def get_all_users(self, limit: int = 20, offset: int = 0) -> Dict[str, Any]:
        """
        Get all users with pagination.
        
        Args:
            limit: Maximum number of users to return
            offset: Number of users to skip
            
        Returns:
            Dictionary with success status, users list, and count
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            users = []
            total_count = 0
            
            with conn.cursor() as cur:
                # Get total count
                cur.execute("SELECT COUNT(*) FROM users")
                total_count = cur.fetchone()[0]
                
                # Get paginated users
                cur.execute("""
                    SELECT 
                        user_id, username, email, full_name, role, 
                        created_at, last_login, is_active, avatar_url
                    FROM users
                    ORDER BY created_at DESC
                    LIMIT %s OFFSET %s
                """, (limit, offset))
                
                for row in cur.fetchall():
                    users.append({
                        "user_id": str(row[0]),
                        "username": row[1],
                        "email": row[2],
                        "full_name": row[3],
                        "role": row[4],
                        "created_at": row[5].isoformat() if row[5] else None,
                        "last_login": row[6].isoformat() if row[6] else None,
                        "is_active": row[7],
                        "avatar_url": row[8]
                    })
            
            return {
                "success": True, 
                "users": users, 
                "total": total_count,
                "page": (offset // limit) + 1,
                "total_pages": (total_count + limit - 1) // limit  # Ceiling division
            }
        
        except Exception as e:
            return {"success": False, "error": f"Failed to retrieve users: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def update_user_role(self, user_id: str, new_role: str) -> Dict[str, Any]:
        """
        Update a user's role.
        
        Args:
            user_id: ID of the user to update
            new_role: New role for the user ('user' or 'admin')
            
        Returns:
            Dictionary with success status and message
        """
        if new_role not in ['user', 'admin']:
            return {"success": False, "error": "Invalid role specified"}
        
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            with conn.cursor() as cur:
                # Check if user exists
                cur.execute("SELECT 1 FROM users WHERE user_id = %s", (user_id,))
                if not cur.fetchone():
                    return {"success": False, "error": "User not found"}
                
                # Update user role
                cur.execute("""
                    UPDATE users 
                    SET role = %s::user_role
                    WHERE user_id = %s
                """, (new_role, user_id))
                
                conn.commit()
            
            return {"success": True, "message": f"User role updated to {new_role}"}
        
        except Exception as e:
            return {"success": False, "error": f"Failed to update user role: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def admin_create_user(
        self, username: str, email: str, password: str, 
        full_name: str = "", role: str = "user"
    ) -> Dict[str, Any]:
        """
        Create a new user (admin function).
        
        Args:
            username: Username for the new user
            email: Email for the new user
            password: Password for the new user
            full_name: Full name for the new user
            role: Role for the new user ('user' or 'admin')
            
        Returns:
            Dictionary with success status and user_id if successful
        """
        if role not in ['user', 'admin']:
            return {"success": False, "error": "Invalid role specified"}
        
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            # Check if username or email already exists
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT 1 FROM users WHERE username = %s OR email = %s", 
                    (username, email)
                )
                if cur.fetchone():
                    return {"success": False, "error": "Username or email already exists"}
                
                # Hash the password
                password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                
                # Insert new user
                cur.execute("""
                    INSERT INTO users (username, email, password_hash, full_name, role)
                    VALUES (%s, %s, %s, %s, %s::user_role)
                    RETURNING user_id
                """, (username, email, password_hash, full_name, role))
                
                user_id = cur.fetchone()[0]
                conn.commit()
            
            return {"success": True, "user_id": str(user_id), "message": "User created successfully"}
        
        except Exception as e:
            return {"success": False, "error": f"Failed to create user: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def admin_get_user_by_id(self, user_id: str) -> Dict[str, Any]:
        """
        Get user details by ID (admin function).
        
        Args:
            user_id: ID of the user to retrieve
            
        Returns:
            Dictionary with success status and user details if successful
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT 
                        user_id, username, email, full_name, role, 
                        created_at, last_login, is_active, avatar_url
                    FROM users
                    WHERE user_id = %s
                """, (user_id,))
                
                row = cur.fetchone()
                if not row:
                    return {"success": False, "error": "User not found"}
                
                user = {
                    "user_id": str(row[0]),
                    "username": row[1],
                    "email": row[2],
                    "full_name": row[3],
                    "role": row[4],
                    "created_at": row[5].isoformat() if row[5] else None,
                    "last_login": row[6].isoformat() if row[6] else None,
                    "is_active": row[7],
                    "avatar_url": row[8]
                }
            
            return {"success": True, "user": user}
        
        except Exception as e:
            return {"success": False, "error": f"Failed to retrieve user: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def admin_update_user(
        self, user_id: str, 
        username: Optional[str] = None, 
        email: Optional[str] = None,
        full_name: Optional[str] = None,
        role: Optional[str] = None,
        avatar_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Update user information (admin function).
        
        Args:
            user_id: ID of the user to update
            username: New username (optional)
            email: New email (optional)
            full_name: New full name (optional)
            role: New role (optional)
            avatar_url: New avatar URL (optional)
            
        Returns:
            Dictionary with success status and message
        """
        
        # Check if there's anything to update
        update_fields = {}
        if username is not None:
            update_fields["username"] = username
        if email is not None:
            update_fields["email"] = email
        if full_name is not None:
            update_fields["full_name"] = full_name
        if role is not None:
            if role not in ['user', 'admin']:
                return {"success": False, "error": "Invalid role specified"}
            update_fields["role"] = role
        if avatar_url is not None:
            update_fields["avatar_url"] = avatar_url
        
        if not update_fields:
            return {"success": False, "error": "No fields provided for update"}
        
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            with conn.cursor() as cur:
                # Check if user exists
                cur.execute("SELECT 1 FROM users WHERE user_id = %s", (user_id,))
                if not cur.fetchone():
                    return {"success": False, "error": "User not found"}
                
                # Check for username/email conflicts
                if username or email:
                    query = "SELECT 1 FROM users WHERE user_id != %s AND ("
                    params = [user_id]
                    conditions = []
                    
                    if username:
                        conditions.append("username = %s")
                        params.append(username)
                    if email:
                        conditions.append("email = %s")
                        params.append(email)
                    
                    query += " OR ".join(conditions) + ")"
                    
                    cur.execute(query, tuple(params))
                    if cur.fetchone():
                        return {"success": False, "error": "Username or email already in use"}
                
                # Build and execute the update query
                set_clauses = []
                params = []
                
                for key, value in update_fields.items():
                    set_clauses.append(f"{key} = %s")
                    params.append(value)
                
                query = f"UPDATE users SET {', '.join(set_clauses)} WHERE user_id = %s"
                params.append(user_id)
                
                cur.execute(query, tuple(params))
                conn.commit()
            
            return {"success": True, "message": "User updated successfully"}
        
        except Exception as e:
            return {"success": False, "error": f"Failed to update user: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def admin_delete_user(self, user_id: str, soft_delete: bool = True) -> Dict[str, Any]:
        """
        Delete or deactivate a user (admin function).
        
        Args:
            user_id: ID of the user to delete
            soft_delete: If True, deactivate the user instead of deleting
            
        Returns:
            Dictionary with success status and message
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            with conn.cursor() as cur:
                # Check if user exists
                cur.execute("SELECT 1 FROM users WHERE user_id = %s", (user_id,))
                if not cur.fetchone():
                    return {"success": False, "error": "User not found"}
                
                if soft_delete:
                    # Soft delete (deactivate)
                    cur.execute("""
                        UPDATE users 
                        SET is_active = FALSE
                        WHERE user_id = %s
                    """, (user_id,))
                    message = "User deactivated successfully"
                else:
                    # Hard delete (cascade will handle related records)
                    cur.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
                    message = "User deleted successfully"
                
                conn.commit()
            
            return {"success": True, "message": message}
        
        except Exception as e:
            return {"success": False, "error": f"Failed to delete user: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def admin_toggle_user_status(self, user_id: str) -> Dict[str, Any]:
        """
        Toggle a user's active status (admin function).
        
        Args:
            user_id: ID of the user to toggle status
            
        Returns:
            Dictionary with success status, message, and new status
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            new_status = None
            
            with conn.cursor() as cur:
                # Check if user exists and get current status
                cur.execute("SELECT is_active FROM users WHERE user_id = %s", (user_id,))
                row = cur.fetchone()
                if not row:
                    return {"success": False, "error": "User not found"}
                
                current_status = row[0]
                new_status = not current_status
                
                # Toggle status
                cur.execute("""
                    UPDATE users 
                    SET is_active = %s
                    WHERE user_id = %s
                """, (new_status, user_id))
                
                conn.commit()
            
            status_text = "activated" if new_status else "deactivated"
            return {
                "success": True, 
                "message": f"User {status_text} successfully", 
                "is_active": new_status
            }
        
        except Exception as e:
            return {"success": False, "error": f"Failed to toggle user status: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def admin_reset_user_password(self, user_id: str, new_password: Optional[str] = None) -> Dict[str, Any]:
        """
        Reset a user's password (admin function).
        
        Args:
            user_id: ID of the user to reset password
            new_password: New password (if None, a random password will be generated)
            
        Returns:
            Dictionary with success status, message, and new password if generated
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            # Generate random password if not provided
            generated_password = None
            if new_password is None:
                # Generate a secure random password
                alphabet = string.ascii_letters + string.digits
                generated_password = ''.join(secrets.choice(alphabet) for _ in range(12))
                new_password = generated_password
            
            with conn.cursor() as cur:
                # Check if user exists
                cur.execute("SELECT 1 FROM users WHERE user_id = %s", (user_id,))
                if not cur.fetchone():
                    return {"success": False, "error": "User not found"}
                
                # Hash the new password
                password_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                
                # Update password
                cur.execute("""
                    UPDATE users 
                    SET password_hash = %s
                    WHERE user_id = %s
                """, (password_hash, user_id))
                
                conn.commit()
            
            result = {
                "success": True,
                "message": "Password reset successfully"
            }
            
            if generated_password:
                result["generated_password"] = generated_password
                
            return result
        
        except Exception as e:
            return {"success": False, "error": f"Failed to reset password: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def get_admin_stats(self) -> Dict[str, Any]:
        """
        Get system statistics for admin dashboard.
        
        Returns:
            Dictionary with various system statistics
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            stats = {}
            
            with conn.cursor() as cur:
                # User statistics
                cur.execute("SELECT COUNT(*) FROM users")
                stats["total_users"] = cur.fetchone()[0]
                
                cur.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'::user_role")
                stats["admin_users"] = cur.fetchone()[0]
                
                cur.execute("SELECT COUNT(*) FROM users WHERE is_active = TRUE")
                stats["active_users"] = cur.fetchone()[0]
                
                # New users in last 7 days
                cur.execute("""
                    SELECT COUNT(*) FROM users 
                    WHERE created_at >= NOW() - INTERVAL '7 days'
                """)
                stats["new_users_last_7_days"] = cur.fetchone()[0]
                
                # User logins in last 7 days
                cur.execute("""
                    SELECT COUNT(*) FROM users 
                    WHERE last_login >= NOW() - INTERVAL '7 days'
                """)
                stats["active_users_last_7_days"] = cur.fetchone()[0]
                
                # Check if books table exists
                cur.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_name = 'books'
                    )
                """)
                
                if cur.fetchone()[0]:
                    # Book statistics
                    cur.execute("SELECT COUNT(*) FROM books")
                    stats["total_books"] = cur.fetchone()[0]
                
                # Check if chat_history table exists
                cur.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_name = 'chat_sessions'
                    )
                """)
                
                if cur.fetchone()[0]:
                    # Chat statistics
                    cur.execute("SELECT COUNT(*) FROM chat_sessions")
                    stats["total_chat_sessions"] = cur.fetchone()[0]
                    
                    cur.execute("""
                        SELECT COUNT(*) FROM chat_sessions 
                        WHERE created_at >= NOW() - INTERVAL '7 days'
                    """)
                    stats["new_chat_sessions_last_7_days"] = cur.fetchone()[0]
                
                # Check if bookshelf table exists
                cur.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_name = 'bookshelf'
                    )
                """)
                
                if cur.fetchone()[0]:
                    # Bookshelf statistics
                    cur.execute("SELECT COUNT(*) FROM bookshelf")
                    stats["total_bookshelf_items"] = cur.fetchone()[0]
                
                # Check if favorites table exists
                cur.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_name = 'favorites'
                    )
                """)
                
                if cur.fetchone()[0]:
                    # Favorites statistics
                    cur.execute("SELECT COUNT(*) FROM favorites")
                    stats["total_favorites"] = cur.fetchone()[0]
            
            return {"success": True, "stats": stats}
        
        except Exception as e:
            return {"success": False, "error": f"Failed to get admin statistics: {str(e)}"}
        finally:
            if conn:
                conn.close()


# Dependency to inject the UserService
def get_user_service():
    """
    Dependency for injecting the UserService.
    """
    return UserService()
