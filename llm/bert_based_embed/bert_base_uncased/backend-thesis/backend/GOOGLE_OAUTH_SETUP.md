# Google OAuth Implementation Guide

## 🎯 Overview

This guide provides comprehensive instructions for setting up and using Google OAuth authentication in your FastAPI backend.

## 📋 Prerequisites

- Google Cloud Console account
- FastAPI backend running
- PostgreSQL database with updated schema

## 🔧 Setup Instructions

### 1. Create Google OAuth Credentials

1. **Go to Google Cloud Console**: https://console.cloud.google.com/
2. **Create a new project** (or select existing one)
3. **Enable Google+ API**:

   - Navigate to "APIs & Services" → "Library"
   - Search for "Google+ API"
   - Click "Enable"

4. **Create OAuth 2.0 Credentials**:
   - Go to "APIs & Services" → "Credentials"
   - Click "Create Credentials" → "OAuth client ID"
   - Choose "Web application"
   - Add authorized redirect URIs:
     - Development: `http://localhost:8000/api/v1/auth/google/callback`
     - Production: `https://yourdomain.com/api/v1/auth/google/callback`
   - Save the **Client ID** and **Client Secret**

### 2. Update Environment Variables

Edit your `.env` file:

```env
# Google OAuth Configuration
GOOGLE_CLIENT_ID=your_actual_client_id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your_actual_client_secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/v1/auth/google/callback
```

**Production settings** (update for deployment):

```env
GOOGLE_REDIRECT_URI=https://yourdomain.com/api/v1/auth/google/callback
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

Required packages:

- `httpx>=0.24.0` - For async HTTP requests
- `authlib>=1.2.0` - OAuth library
- `itsdangerous>=2.1.0` - For secure state tokens

### 4. Database Schema

Your database should already have these columns (as you mentioned):

```sql
ALTER TABLE users
ADD COLUMN provider VARCHAR(50) DEFAULT 'local',
ADD COLUMN provider_id VARCHAR(100);
```

Verify the schema:

```sql
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'users'
AND column_name IN ('provider', 'provider_id');
```

## 🚀 API Endpoints

### 1. Initiate Google Login

```http
GET /api/v1/auth/google/login
```

**Response:**

```json
{
  "auth_url": "https://accounts.google.com/o/oauth2/v2/auth?client_id=...",
  "state": "random_state_token"
}
```

**Usage:**

- Redirect user to the `auth_url`
- Google will authenticate and redirect back to your callback

### 2. OAuth Callback (Handled by Google)

```http
GET /api/v1/auth/google/callback?code=AUTH_CODE&state=STATE_TOKEN
```

**Response:**

```json
{
  "success": true,
  "message": "Login successful",
  "user": {
    "user_id": "uuid",
    "username": "john_doe",
    "email": "john@example.com",
    "full_name": "John Doe",
    "role": "user",
    "avatar_url": "https://..."
  },
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "is_new_user": false
}
```

### 3. Manual Token Exchange (For Mobile/SPA)

```http
POST /api/v1/auth/google/token
Content-Type: application/json

{
  "code": "authorization_code_from_google"
}
```

### 4. Get Auth URL Only

```http
GET /api/v1/auth/google/url
```

## 💻 Frontend Integration Examples

### React/Next.js Example

```javascript
// 1. Initiate login
const handleGoogleLogin = async () => {
  try {
    const response = await fetch(
      'http://localhost:8000/api/v1/auth/google/login'
    );
    const data = await response.json();

    // Redirect to Google
    window.location.href = data.auth_url;
  } catch (error) {
    console.error('Login failed:', error);
  }
};

// 2. Handle callback (in your callback page)
useEffect(() => {
  const params = new URLSearchParams(window.location.search);
  const code = params.get('code');
  const state = params.get('state');

  if (code) {
    handleCallback(code);
  }
}, []);

const handleCallback = async (code) => {
  try {
    const response = await fetch(
      `http://localhost:8000/api/v1/auth/google/callback?code=${code}`,
      { method: 'GET' }
    );

    const data = await response.json();

    if (data.success) {
      // Store token
      localStorage.setItem('access_token', data.access_token);
      localStorage.setItem('user', JSON.stringify(data.user));

      // Redirect to dashboard
      window.location.href = '/dashboard';
    }
  } catch (error) {
    console.error('Callback failed:', error);
  }
};
```

### Vue.js Example

```javascript
// Login component
export default {
  methods: {
    async loginWithGoogle() {
      try {
        const response = await fetch('http://localhost:8000/api/v1/auth/google/login');
        const data = await response.json();
        window.location.href = data.auth_url;
      } catch (error) {
        console.error('Login failed:', error);
      }
    }
  }
}

// Callback component
export default {
  async mounted() {
    const code = this.$route.query.code;
    if (code) {
      try {
        const response = await fetch(
          `http://localhost:8000/api/v1/auth/google/callback?code=${code}`
        );
        const data = await response.json();

        if (data.success) {
          this.$store.commit('setToken', data.access_token);
          this.$store.commit('setUser', data.user);
          this.$router.push('/dashboard');
        }
      } catch (error) {
        console.error('Callback failed:', error);
      }
    }
  }
}
```

### Angular Example

```typescript
// auth.service.ts
import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private apiUrl = 'http://localhost:8000/api/v1/auth';

  constructor(private http: HttpClient) {}

  async loginWithGoogle() {
    const response = await this.http
      .get<any>(`${this.apiUrl}/google/login`)
      .toPromise();

    window.location.href = response.auth_url;
  }

  async handleCallback(code: string) {
    return this.http
      .get<any>(`${this.apiUrl}/google/callback?code=${code}`)
      .toPromise();
  }
}
```

## 🔐 Security Best Practices

### 1. State Parameter (CSRF Protection)

The implementation includes state parameter validation to prevent CSRF attacks. The state is:

- Generated on the backend
- Validated during callback
- Single-use (deleted after validation)

### 2. HTTPS in Production

Always use HTTPS in production:

```env
GOOGLE_REDIRECT_URI=https://yourdomain.com/api/v1/auth/google/callback
```

### 3. Secure Token Storage (Frontend)

```javascript
// ✅ Good - HttpOnly cookies (recommended)
// Set on backend:
response.set_cookie(
  (key = 'access_token'),
  (value = token),
  (httponly = True),
  (secure = True),
  (samesite = 'lax')
);

// ⚠️ Acceptable - localStorage (for SPA)
localStorage.setItem('access_token', token);

// ❌ Bad - Regular cookies (vulnerable to XSS)
document.cookie = `token=${token}`;
```

### 4. Token Refresh

Currently using JWT with 24-hour expiration. For production, consider:

- Implementing refresh tokens
- Shorter access token expiration
- Token rotation

## 🧪 Testing

### Manual Testing

1. **Start your backend:**

```bash
uvicorn app.main:app --reload
```

2. **Test the auth URL endpoint:**

```bash
curl http://localhost:8000/api/v1/auth/google/login
```

3. **Open the auth URL in browser:**

- Copy the `auth_url` from response
- Paste in browser
- Complete Google authentication
- You'll be redirected to callback with code

### Using Swagger UI

1. Navigate to: `http://localhost:8000/docs`
2. Find the **OAuth** section
3. Test endpoints:
   - `/api/v1/auth/google/login` - Get auth URL
   - `/api/v1/auth/google/callback` - Test callback
   - `/api/v1/auth/google/token` - Test token exchange

## 🐛 Troubleshooting

### Error: "redirect_uri_mismatch"

**Solution:** Ensure redirect URI in Google Console matches exactly:

```
http://localhost:8000/api/v1/auth/google/callback
```

### Error: "invalid_client"

**Solution:** Check your Client ID and Secret in `.env`

### Error: "Database connection failed"

**Solution:** Verify PostgreSQL connection and schema:

```sql
-- Check users table has OAuth columns
\d users;
```

### Error: "Email already registered with local provider"

**Solution:** This is expected behavior. User registered with email/password cannot use OAuth with same email. Options:

1. Allow account linking (future feature)
2. Use different email
3. Login with original method

## 📊 Database Queries

### Check OAuth users

```sql
SELECT user_id, username, email, provider, provider_id, created_at
FROM users
WHERE provider = 'google';
```

### Count users by provider

```sql
SELECT provider, COUNT(*) as count
FROM users
GROUP BY provider;
```

### Find user by Google ID

```sql
SELECT * FROM users
WHERE provider = 'google' AND provider_id = 'google_user_id';
```

## 🔄 Flow Diagrams

### OAuth Login Flow

```
User → Frontend → Backend(/auth/google/login) → Google OAuth
                                                      ↓
User ← Frontend ← Backend(/auth/google/callback) ← Google
        ↓
    Save Token → Use API with JWT
```

### New User Registration Flow

```
1. User clicks "Login with Google"
2. Backend redirects to Google
3. User authenticates with Google
4. Google redirects back with code
5. Backend exchanges code for user info
6. Backend checks if user exists:
   - NO → Create new user with:
     * Unique username from email
     * Random password (unused)
     * provider = 'google'
     * provider_id = Google user ID
   - YES → Update last_login
7. Backend generates JWT
8. Return user info + JWT to frontend
```

## 🚢 Production Deployment

### Environment Variables

```env
# Production .env
GOOGLE_CLIENT_ID=prod_client_id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=prod_client_secret
GOOGLE_REDIRECT_URI=https://api.yourdomain.com/api/v1/auth/google/callback

# Use Redis for state storage
REDIS_URL=redis://localhost:6379
```

### Google Console Production Setup

1. Add production redirect URI
2. Update authorized domains
3. Consider domain verification
4. Enable production mode

### Additional Security

```python
# Add rate limiting
from slowapi import Limiter

limiter = Limiter(key_func=get_remote_address)

@router.get("/google/login")
@limiter.limit("5/minute")
async def google_login(...):
    ...
```

## 📚 Additional Resources

- [Google OAuth 2.0 Documentation](https://developers.google.com/identity/protocols/oauth2)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [OAuth 2.0 Best Practices](https://datatracker.ietf.org/doc/html/draft-ietf-oauth-security-topics)

## ✅ Checklist

- [ ] Google OAuth credentials created
- [ ] Environment variables configured
- [ ] Dependencies installed
- [ ] Database schema updated
- [ ] Backend tested with Swagger
- [ ] Frontend integration completed
- [ ] Error handling tested
- [ ] Security measures implemented
- [ ] Production deployment prepared

## 🆘 Support

If you encounter issues:

1. Check the logs: `tail -f app.log`
2. Verify environment variables
3. Test database connectivity
4. Check Google Console settings
5. Review API responses in browser DevTools

---

**Note:** Remember to never commit your `.env` file with real credentials to version control!
