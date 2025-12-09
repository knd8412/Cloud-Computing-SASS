"""
API Key Authentication Module for LLM Service
Implements header-based API key validation using FastAPI's security utilities.
"""
from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader
import logging

logger = logging.getLogger("llm-service.api_auth")

# Define API key header name
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# In-memory API key store (in production, use database)
# Format: {api_key: user_info}
VALID_API_KEYS = {
    "dev-llm-key-11111": {
        "user_id": "llm_user_001",
        "name": "Developer User",
        "role": "developer"
    },
    "test-llm-key-22222": {
        "user_id": "llm_user_002", 
        "name": "Test User",
        "role": "tester"
    },
}


def check_api_key(api_key: str) -> bool:
    """
    Check if provided API key is valid.
    
    Args:
        api_key: API key string from request header
        
    Returns:
        bool: True if valid, False otherwise
    """
    return api_key in VALID_API_KEYS


def get_user_from_api_key(api_key: str) -> dict:
    """
    Retrieve user information associated with API key.
    
    Args:
        api_key: Valid API key string
        
    Returns:
        dict: User information dictionary
    """
    return VALID_API_KEYS.get(api_key)


async def get_api_key(api_key_header: str = Security(api_key_header)) -> dict:
    """
    Dependency function to validate API key and return user info.
    This is used as a FastAPI dependency to protect endpoints.
    
    Args:
        api_key_header: API key extracted from X-API-Key header
        
    Returns:
        dict: User information if valid
        
    Raises:
        HTTPException: 401 if API key is missing or invalid
    """
    if not api_key_header:
        logger.warning("API key missing in request")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Include X-API-Key header in your request."
        )
    
    if not check_api_key(api_key_header):
        logger.warning(f"Invalid API key attempted: {api_key_header[:10]}...")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )
    
    user_info = get_user_from_api_key(api_key_header)
    logger.info(f"API key validated for user: {user_info['user_id']}")
    return user_info