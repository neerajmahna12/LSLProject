# FastAPI SSO Authentication with Redis Session Management

A complete FastAPI application implementing Single Sign-On (SSO) authentication with Redis-based session management.

## Features

- 🔐 SSO/OAuth2 authentication flow
- 📦 Redis session management
- 🔑 JWT token generation and validation
- 🛡️ Protected routes with authentication middleware
- 🍪 Secure session cookies
- ✅ CSRF protection with state tokens
- 📊 Health check endpoint

## Prerequisites

- Python 3.8+
- Redis server running
- SSO provider credentials (OAuth2 compatible)

## Installation

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd fastapi-saml-auth
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables**
   Create a `.env` file in the root directory:
   ```env
   # Redis Configuration
   REDIS_HOST=localhost
   REDIS_PORT=6379
   REDIS_DB=0
   REDIS_PASSWORD=

   # JWT Configuration
   JWT_SECRET_KEY=your-secret-key-change-in-production
   ACCESS_TOKEN_EXPIRE_MINUTES=60

   # SSO Provider Configuration
   SSO_CLIENT_ID=your-client-id
   SSO_CLIENT_SECRET=your-client-secret
   SSO_AUTHORIZATION_URL=https://sso.provider.com/oauth/authorize
   SSO_TOKEN_URL=https://sso.provider.com/oauth/token
   SSO_USERINFO_URL=https://sso.provider.com/oauth/userinfo
   SSO_REDIRECT_URI=http://localhost:8000/auth/callback
   SSO_SCOPE=openid profile email

   # Frontend URL
   FRONTEND_URL=http://localhost:3000
   ```

4. **Start Redis server**
   ```bash
   # Using Docker
   docker run -d -p 6379:6379 redis:latest

   # Or using local Redis installation
   redis-server
   ```

## Running the Application

```bash
# Development server
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Or using Python
python main.py
```

The API will be available at `http://localhost:8000`

## API Endpoints

### Public Endpoints

- `GET /` - API information and available endpoints
- `GET /health` - Health check (Redis connection status)
- `GET /auth/login` - Initiate SSO login flow
- `GET /auth/callback` - SSO callback handler
- `POST /auth/logout` - Logout and clear session

### Protected Endpoints

- `GET /auth/me` - Get current user information
- `GET /protected` - Example protected route

## Usage

### 1. Initiate Login

Navigate to or redirect user to:
```
GET http://localhost:8000/auth/login
```

This will redirect the user to the SSO provider for authentication.

### 2. Authentication Flow

1. User is redirected to SSO provider
2. User authenticates with SSO provider
3. SSO provider redirects back to `/auth/callback` with authorization code
4. Application exchanges code for access token
5. Application retrieves user information
6. Application creates JWT token and stores session in Redis
7. User is redirected to frontend with JWT token

### 3. Access Protected Routes

Include the JWT token in the Authorization header:
```bash
curl -H "Authorization: Bearer <your-jwt-token>" http://localhost:8000/auth/me
```

### 4. Logout

```bash
POST http://localhost:8000/auth/logout
```

This clears the session from Redis and removes the session cookie.

## Project Structure

```
fastapi-saml-auth/
├── main.py              # FastAPI application and routes
├── redis_session.py     # Redis session management
├── auth_utils.py        # JWT utilities and authentication
├── config.py            # Configuration settings
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## Configuration

### SSO Provider Setup

Configure your SSO provider (e.g., Okta, Auth0, Azure AD) with:
- **Redirect URI**: `http://localhost:8000/auth/callback` (or your production URL)
- **Allowed scopes**: `openid profile email`
- **Response type**: `code` (Authorization Code flow)

### Redis Configuration

The application uses Redis for session storage. Sessions expire after 1 hour by default.

### JWT Configuration

JWT tokens are used for API authentication. Configure:
- `JWT_SECRET_KEY`: Strong random secret key
- `ACCESS_TOKEN_EXPIRE_MINUTES`: Token expiration time

## Security Considerations

1. **Change JWT Secret Key**: Use a strong, random secret key in production
2. **HTTPS**: Enable HTTPS in production and set `secure=True` for cookies
3. **CORS**: Configure CORS origins appropriately for production
4. **Redis Security**: Use Redis password and TLS in production
5. **Environment Variables**: Never commit `.env` file to version control

## Testing

Test the health endpoint:
```bash
curl http://localhost:8000/health
```

Test protected endpoint (requires authentication):
```bash
curl -H "Authorization: Bearer <token>" http://localhost:8000/protected
```

## Troubleshooting

### Redis Connection Issues

- Ensure Redis server is running
- Check Redis host and port configuration
- Verify Redis password if required

### SSO Authentication Issues

- Verify SSO provider credentials
- Check redirect URI matches SSO provider configuration
- Ensure SSO provider endpoints are accessible

## License

MIT
