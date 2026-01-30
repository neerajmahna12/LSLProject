import redis
import json
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)

class RedisSessionManager:
    """
    Redis-based session management
    """
    
    def __init__(
        self,
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0,
        redis_password: Optional[str] = None,
        key_prefix: str = "session:"
    ):
        """
        Initialize Redis connection
        
        Args:
            redis_host: Redis server host
            redis_port: Redis server port
            redis_db: Redis database number
            redis_password: Redis password (if required)
            key_prefix: Prefix for session keys
        """
        self.key_prefix = key_prefix
        try:
            self.redis_client = redis.Redis(
                host=redis_host,
                port=redis_port,
                db=redis_db,
                password=redis_password,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            # Test connection
            self.redis_client.ping()
            logger.info("Connected to Redis successfully")
        except redis.ConnectionError as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error connecting to Redis: {e}")
            raise
    
    def _get_key(self, session_id: str) -> str:
        """Generate Redis key for session"""
        return f"{self.key_prefix}{session_id}"
    
    def set_session(
        self,
        session_id: str,
        data: Dict[str, Any],
        expire_seconds: int = 3600
    ) -> bool:
        """
        Store session data in Redis
        
        Args:
            session_id: Unique session identifier
            data: Session data to store
            expire_seconds: Session expiration time in seconds
        
        Returns:
            True if successful, False otherwise
        """
        try:
            key = self._get_key(session_id)
            json_data = json.dumps(data)
            self.redis_client.setex(
                name=key,
                time=expire_seconds,
                value=json_data
            )
            logger.debug(f"Session {session_id} stored successfully")
            return True
        except Exception as e:
            logger.error(f"Error storing session {session_id}: {e}")
            return False
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve session data from Redis
        
        Args:
            session_id: Unique session identifier
        
        Returns:
            Session data dictionary or None if not found
        """
        try:
            key = self._get_key(session_id)
            json_data = self.redis_client.get(key)
            if json_data:
                return json.loads(json_data)
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Error decoding session {session_id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error retrieving session {session_id}: {e}")
            return None
    
    def update_session(
        self,
        session_id: str,
        data: Dict[str, Any],
        expire_seconds: Optional[int] = None
    ) -> bool:
        """
        Update existing session data
        
        Args:
            session_id: Unique session identifier
            data: New session data (will be merged with existing)
            expire_seconds: Optional new expiration time
        
        Returns:
            True if successful, False otherwise
        """
        try:
            existing_data = self.get_session(session_id) or {}
            existing_data.update(data)
            
            key = self._get_key(session_id)
            json_data = json.dumps(existing_data)
            
            if expire_seconds:
                self.redis_client.setex(
                    name=key,
                    time=expire_seconds,
                    value=json_data
                )
            else:
                # Preserve existing TTL
                ttl = self.redis_client.ttl(key)
                if ttl > 0:
                    self.redis_client.setex(
                        name=key,
                        time=ttl,
                        value=json_data
                    )
                else:
                    self.redis_client.set(
                        name=key,
                        value=json_data
                    )
            
            logger.debug(f"Session {session_id} updated successfully")
            return True
        except Exception as e:
            logger.error(f"Error updating session {session_id}: {e}")
            return False
    
    def delete_session(self, session_id: str) -> bool:
        """
        Delete session from Redis
        
        Args:
            session_id: Unique session identifier
        
        Returns:
            True if successful, False otherwise
        """
        try:
            key = self._get_key(session_id)
            result = self.redis_client.delete(key)
            logger.debug(f"Session {session_id} deleted: {result > 0}")
            return result > 0
        except Exception as e:
            logger.error(f"Error deleting session {session_id}: {e}")
            return False
    
    def extend_session(self, session_id: str, expire_seconds: int = 3600) -> bool:
        """
        Extend session expiration time
        
        Args:
            session_id: Unique session identifier
            expire_seconds: New expiration time in seconds
        
        Returns:
            True if successful, False otherwise
        """
        try:
            key = self._get_key(session_id)
            if self.redis_client.exists(key):
                self.redis_client.expire(key, expire_seconds)
                logger.debug(f"Session {session_id} extended to {expire_seconds}s")
                return True
            return False
        except Exception as e:
            logger.error(f"Error extending session {session_id}: {e}")
            return False
    
    def check_connection(self) -> bool:
        """
        Check if Redis connection is alive
        
        Returns:
            True if connected, False otherwise
        """
        try:
            self.redis_client.ping()
            return True
        except Exception:
            return False
    
    def get_all_sessions(self, pattern: str = "*") -> Dict[str, Dict[str, Any]]:
        """
        Get all sessions matching pattern (use with caution in production)
        
        Args:
            pattern: Redis key pattern to match
        
        Returns:
            Dictionary of session_id -> session_data
        """
        try:
            keys = self.redis_client.keys(f"{self.key_prefix}{pattern}")
            sessions = {}
            for key in keys:
                session_id = key.replace(self.key_prefix, "")
                sessions[session_id] = self.get_session(session_id)
            return sessions
        except Exception as e:
            logger.error(f"Error getting all sessions: {e}")
            return {}
