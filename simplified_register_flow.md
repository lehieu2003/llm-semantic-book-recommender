# Quy trình đăng ký đơn giản hóa - Chỉ sử dụng OTP

## Thay đổi cần thực hiện:

### 1. Cập nhật API endpoint `/register`:

- Loại bỏ việc gửi email verification
- Chỉ lưu vào `pending_registrations` và gửi OTP ngay lập tức

### 2. Quy trình mới:

```
User gọi /register (POST)
  → Kiểm tra username/email tồn tại
  → Lưu vào pending_registrations
  → Gửi OTP qua email
  → Trả về success với message "Mã OTP đã được gửi"

User gọi /verify-otp (POST)
  → Kiểm tra OTP hợp lệ
  → Chuyển data từ pending_registrations → users
  → Xóa pending_registrations và otp_verifications
  → Tạo JWT token và trả về (đăng nhập luôn)
```

### 3. Loại bỏ các method không cần thiết:

- `_update_pending_registration`
- `_generate_verification_token`
- Các endpoint verify-email liên quan

### 4. Cập nhật `register_user_with_verification`:

```python
async def register_user_with_verification(
    self,
    username: str,
    email: str,
    password: str,
    full_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Register a new user and send OTP for verification.
    """
    try:
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}

        with conn.cursor() as cur:
            # Check if user already exists
            cur.execute(
                "SELECT user_id FROM users WHERE username = %s OR email = %s",
                (username, email)
            )
            if cur.fetchone():
                return {
                    "success": False,
                    "error": "Username hoặc email đã tồn tại"
                }

            # Hash password
            hashed_pw = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

            # Insert or update pending registration
            cur.execute("""
                INSERT INTO pending_registrations
                (username, email, password_hash, full_name, created_at)
                VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                ON CONFLICT (email) DO UPDATE SET
                    username = EXCLUDED.username,
                    password_hash = EXCLUDED.password_hash,
                    full_name = EXCLUDED.full_name,
                    updated_at = CURRENT_TIMESTAMP
            """, (username, email, hashed_pw.decode('utf-8'), full_name or ""))

            conn.commit()

            # Send OTP immediately
            otp_result = await self.send_otp_email(email)
            if not otp_result["success"]:
                return otp_result

            return {
                "success": True,
                "message": "Đăng ký thành công! Mã OTP đã được gửi đến email của bạn.",
                "email": email
            }

    except Exception as e:
        print(f"❌ Error in register: {str(e)}")
        return {
            "success": False,
            "error": f"Đăng ký thất bại: {str(e)}"
        }
    finally:
        if conn:
            conn.close()
```

### 5. Giữ nguyên các method OTP:

- `send_otp_email()` - đã hoàn chỉnh
- `verify_otp_code()` - đã hoàn chỉnh, tự động đăng nhập sau verify

### 6. API endpoints cần thiết:

- `POST /users/register` → `register_user_with_verification`
- `POST /users/send-otp` → `send_otp_email`
- `POST /users/verify-otp` → `verify_otp_code`

### 7. Loại bỏ các API không cần:

- `/verify-email` (GET/POST)
- `/resend-verification` (POST)

Quy trình này đơn giản hơn nhiều và chỉ cần 2 bước:

1. Đăng ký → nhận OTP
2. Nhập OTP → đăng nhập thành công
