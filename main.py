## Comments by Neeraj Mahna
from fastapi import FastAPI, Request, Depends, HTTPException, status
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import secrets
import httpx
from datetime import datetime, timedelta
import os

from redis_session import RedisSessionManager
from auth_utils import create_access_token, verify_token, get_current_user

app = FastAPI(title="FastAPI SSO Authentication", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Redis session manager
redis_session = RedisSessionManager(
    redis_host=os.getenv("REDIS_HOST", "localhost"),
    redis_port=int(os.getenv("REDIS_PORT", 6379)),
    redis_db=int(os.getenv("REDIS_DB", 0)),
    redis_password=os.getenv("REDIS_PASSWORD", None)
)

# Security
security = HTTPBearer()

# Configuration (should be in environment variables)
SSO_CONFIG = {
    "client_id": os.getenv("SSO_CLIENT_ID", "your-client-id"),
    "client_secret": os.getenv("SSO_CLIENT_SECRET", "your-client-secret"),
    "authorization_url": os.getenv("SSO_AUTHORIZATION_URL", "https://sso.provider.com/oauth/authorize"),
    "token_url": os.getenv("SSO_TOKEN_URL", "https://sso.provider.com/oauth/token"),
    "userinfo_url": os.getenv("SSO_USERINFO_URL", "https://sso.provider.com/oauth/userinfo"),
    "redirect_uri": os.getenv("SSO_REDIRECT_URI", "http://localhost:8000/auth/callback"),
    "scope": os.getenv("SSO_SCOPE", "openid profile email")
}

# Pydantic models
class User(BaseModel):
    id: str
    email: str
    name: Optional[str] = None
    roles: Optional[list] = []

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: User

@app.get("/")
async def root():
    return {
        "message": "FastAPI SSO Authentication API",
        "endpoints": {
            "login": "/auth/login",
            "callback": "/auth/callback",
            "logout": "/auth/logout",
            "me": "/auth/me",
            "protected": "/protected"
        }
    }

@app.get("/auth/login")
async def login(request: Request):
    """
    Initiate SSO login flow
    Redirects user to SSO provider
    """
    # Generate state token for CSRF protection
    state = secrets.token_urlsafe(32)
    
    # Store state in Redis session (expires in 10 minutes)
    session_id = request.cookies.get("session_id")
    if not session_id:
        session_id = secrets.token_urlsafe(32)
    
    redis_session.set_session(
        session_id=session_id,
        data={"state": state},
        expire_seconds=600
    )
    
    # Build authorization URL
    auth_params = {
        "response_type": "code",
        "client_id": SSO_CONFIG["client_id"],
        "redirect_uri": SSO_CONFIG["redirect_uri"],
        "scope": SSO_CONFIG["scope"],
        "state": state
    }
    
    auth_url = f"{SSO_CONFIG['authorization_url']}?" + "&".join(
        [f"{k}={v}" for k, v in auth_params.items()]
    )
    
    response = RedirectResponse(url=auth_url)
    response.set_cookie(
        key="session_id",
        value=session_id,
        httponly=True,
        secure=True,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=3600
    )
    return response

@app.get("/auth/callback")
async def callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None
):
    """
    Handle SSO callback after user authentication
    """
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"SSO authentication error: {error}"
        )
    
    if not code or not state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing code or state parameter"
        )
    
    # Verify state token
    session_id = request.cookies.get("session_id")
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Session not found"
        )
    
    session_data = redis_session.get_session(session_id)
    if not session_data or session_data.get("state") != state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid state token"
        )
    
    # Exchange authorization code for access token
    try:
        async with httpx.AsyncClient() as client:
            token_response = await client.post(
                SSO_CONFIG["token_url"],
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": SSO_CONFIG["redirect_uri"],
                    "client_id": SSO_CONFIG["client_id"],
                    "client_secret": SSO_CONFIG["client_secret"]
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            token_response.raise_for_status()
            token_data = token_response.json()
    except httpx.HTTPError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to exchange token: {str(e)}"
        )
    
    access_token = token_data.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No access token received"
        )
    
    # Get user information
    try:
        async with httpx.AsyncClient() as client:
            user_response = await client.get(
                SSO_CONFIG["userinfo_url"],
                headers={"Authorization": f"Bearer {access_token}"}
            )
            user_response.raise_for_status()
            user_data = user_response.json()
    except httpx.HTTPError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user info: {str(e)}"
        )
    
    # Create user object
    user = User(
        id=user_data.get("sub") or user_data.get("id"),
        email=user_data.get("email"),
        name=user_data.get("name") or user_data.get("username"),
        roles=user_data.get("roles", [])
    )
    
    # Create JWT token for our application
    jwt_token = create_access_token(data={"sub": user.id, "email": user.email})
    
    # Store user session in Redis
    redis_session.set_session(
        session_id=session_id,
        data={
            "user_id": user.id,
            "email": user.email,
            "access_token": jwt_token
        },
        expire_seconds=3600  # 1 hour
    )
    
    # Redirect to frontend or return token
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
    response = RedirectResponse(url=f"{frontend_url}/auth/success?token={jwt_token}")
    return response

@app.post("/auth/logout")
async def logout(request: Request):
    """
    Logout user and clear session
    """
    session_id = request.cookies.get("session_id")
    if session_id:
        redis_session.delete_session(session_id)
    
    response = RedirectResponse(url="/")
    response.delete_cookie("session_id")
    return {"message": "Logged out successfully"}

@app.get("/auth/me", response_model=User)
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """
    Get current authenticated user information
    """
    return User(
        id=current_user["sub"],
        email=current_user["email"],
        name=current_user.get("name"),
        roles=current_user.get("roles", [])
    )

@app.get("/protected")
async def protected_route(current_user: dict = Depends(get_current_user)):
    """
    Example protected route
    """
    return {
        "message": "This is a protected route",
        "user": current_user,
        "timestamp": datetime.utcnow().isoformat()
    }

@app.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    redis_status = redis_session.check_connection()
    return {
        "status": "healthy" if redis_status else "unhealthy",
        "redis": "connected" if redis_status else "disconnected",
        "timestamp": datetime.utcnow().isoformat()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
