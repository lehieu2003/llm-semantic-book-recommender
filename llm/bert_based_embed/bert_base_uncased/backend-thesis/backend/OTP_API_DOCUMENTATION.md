# API OTP Verification cho Mobile

Tài liệu này mô tả cách sử dụng API OTP verification dành cho mobile app.

## Tổng quan

- **Web**: Sử dụng email verification với token qua link `/verify-email/{token}`
- **Mobile**: Sử dụng OTP 6 chữ số qua 2 endpoints mới:
  - `/send-otp`: Gửi mã OTP qua email
  - `/verify-otp`: Xác minh mã OTP

## Cài đặt

1. Tạo bảng `otp_verifications`:

```bash
cd backend
python db/create_otp_verifications.py
```

## API Endpoints

### 1. Gửi mã OTP

**POST** `/api/v1/users/send-otp`

**Request Body:**

```json
{
  "email": "user@example.com"
}
```

**Response Success:**

```json
{
  "success": true,
  "message": "OTP đã được gửi đến email của bạn. Vui lòng kiểm tra hộp thư.",
  "otp_expires_in_minutes": 15
}
```

**Response Error:**

```json
{
  "detail": "No pending registration found for this email address"
}
```

### 2. Xác minh mã OTP

**POST** `/api/v1/users/verify-otp`

**Request Body:**

```json
{
  "email": "user@example.com",
  "otp_code": "123456"
}
```

**Response Success:**

```json
{
  "success": true,
  "message": "Tài khoản đã được xác minh thành công!",
  "user": {
    "user_id": 123,
    "username": "johndoe",
    "email": "user@example.com",
    "full_name": "John Doe",
    "role": "user",
    "is_verified": true
  },
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "token_type": "bearer"
}
```

**Response Error:**

```json
{
  "detail": "Mã OTP không đúng. Còn lại 4 lần thử."
}
```

## Flow đăng ký cho Mobile

1. **Đăng ký tài khoản**: `POST /register`

   - Tạo pending registration
   - Trả về message yêu cầu xác minh email

2. **Yêu cầu OTP**: `POST /send-otp`

   - Gửi email chứa mã OTP 6 chữ số
   - OTP có hiệu lực 15 phút

3. **Xác minh OTP**: `POST /verify-otp`
   - Nhập mã OTP từ email
   - Tạo tài khoản thực tế nếu OTP đúng
   - Trả về access token để đăng nhập

## Các tính năng bảo mật

- **Giới hạn thử**: Tối đa 5 lần nhập sai
- **Hết hạn**: OTP hết hạn sau 15 phút
- **Mã hóa**: OTP được lưu trữ an toàn trong database
- **Rate limiting**: Prevent spam OTP requests

## Cấu trúc Database

### Bảng `otp_verifications`

```sql
CREATE TABLE otp_verifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    otp_code CHAR(6) NOT NULL,
    otp_expires_at DATETIME NOT NULL,
    attempts INT DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
```

## Error Codes

| HTTP Code | Error Message                 | Mô tả                               |
| --------- | ----------------------------- | ----------------------------------- |
| 404       | No pending registration found | Không tìm thấy đăng ký chờ xác minh |
| 400       | Email is already verified     | Email đã được xác minh              |
| 400       | OTP đã hết hạn                | Mã OTP đã hết hiệu lực              |
| 400       | Đã vượt quá số lần thử        | Nhập sai quá 5 lần                  |
| 400       | Mã OTP không đúng             | Mã nhập vào không khớp              |

## Testing

### Postman Collection

```json
{
  "info": {
    "name": "OTP Verification API",
    "description": "API endpoints for mobile OTP verification"
  },
  "item": [
    {
      "name": "Send OTP",
      "request": {
        "method": "POST",
        "header": [
          {
            "key": "Content-Type",
            "value": "application/json"
          }
        ],
        "body": {
          "mode": "raw",
          "raw": "{\n    \"email\": \"test@example.com\"\n}"
        },
        "url": {
          "raw": "{{baseUrl}}/api/v1/users/send-otp",
          "host": ["{{baseUrl}}"],
          "path": ["api", "v1", "users", "send-otp"]
        }
      }
    },
    {
      "name": "Verify OTP",
      "request": {
        "method": "POST",
        "header": [
          {
            "key": "Content-Type",
            "value": "application/json"
          }
        ],
        "body": {
          "mode": "raw",
          "raw": "{\n    \"email\": \"test@example.com\",\n    \"otp_code\": \"123456\"\n}"
        },
        "url": {
          "raw": "{{baseUrl}}/api/v1/users/verify-otp",
          "host": ["{{baseUrl}}"],
          "path": ["api", "v1", "users", "verify-otp"]
        }
      }
    }
  ]
}
```

## Notes

- OTP chỉ dành cho mobile, web vẫn sử dụng email verification link
- Cần cấu hình SMTP để gửi email
- Có thể tùy chỉnh thời gian hết hạn và số lần thử trong code
- Template email có thể tùy chỉnh theo design của ứng dụng
