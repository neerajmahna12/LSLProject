from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Redis Configuration
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    
    # JWT Configuration
    jwt_secret_key: str = "your-secret-key-change-in-production"
    access_token_expire_minutes: int = 60
    
    # SSO Provider Configuration
    sso_client_id: str = "your-client-id"
    sso_client_secret: str = "your-client-secret"
    sso_authorization_url: str = "https://sso.provider.com/oauth/authorize"
    sso_token_url: str = "https://sso.provider.com/oauth/token"
    sso_userinfo_url: str = "https://sso.provider.com/oauth/userinfo"
    sso_redirect_uri: str = "http://localhost:8000/auth/callback"
    sso_scope: str = "openid profile email"
    
    # Frontend URL
    frontend_url: str = "http://localhost:3000"
    
    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()
