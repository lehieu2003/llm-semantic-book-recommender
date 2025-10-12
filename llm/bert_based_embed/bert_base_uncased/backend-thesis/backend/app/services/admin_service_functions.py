from typing import Optional, Dict, Any, List
import uuid
import secrets
import string
import datetime
import bcrypt


# Add these methods to your existing UserService class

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
                    created_at, last_login, is_active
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
                    "is_active": row[7]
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
                    created_at, last_login, is_active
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
                "is_active": row[7]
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
    role: Optional[str] = None
) -> Dict[str, Any]:
    """
    Update user information (admin function).
    
    Args:
        user_id: ID of the user to update
        username: New username (optional)
        email: New email (optional)
        full_name: New full name (optional)
        role: New role (optional)
        
    Returns:
        Dictionary with success status and message
    """
    if role is not None and role not in ['user', 'admin']:
        return {"success": False, "error": "Invalid role specified"}
    
    # Check if there's anything to update
    update_fields = {}
    if username is not None:
        update_fields["username"] = username
    if email is not None:
        update_fields["email"] = email
    if full_name is not None:
        update_fields["full_name"] = full_name
    if role is not None:
        update_fields["role"] = f"{role}::user_role"
    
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
                if key == "role":
                    set_clauses.append(f"{key} = {value}")
                else:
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
