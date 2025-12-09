"""
Firebase Authentication module for Vision Service.
"""
import os
import logging
from typing import Dict

import firebase_admin
from firebase_admin import auth as firebase_auth, credentials
from fastapi import HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

logger = logging.getLogger("vision-service.auth")

# Initialize Firebase Admin SDK
FIREBASE_KEY_PATH = os.getenv("FIREBASE_KEY_PATH", "/app/firebase-key.json")

try:
    cred = credentials.Certificate(FIREBASE_KEY_PATH)
    firebase_admin.initialize_app(cred)
    logger.info("Firebase Admin SDK initialized successfully")
except Exception as e:
    logger.error("Failed to initialize Firebase Admin SDK: %s", e)
    raise

# Security scheme for FastAPI
security = HTTPBearer()


def get_current_user(credentials: HTTPAuthorizationCredentials = Security(security)) -> Dict:
    """
    Verify Firebase JWT token and return user information.
    
    Args:
        credentials: HTTP Bearer token from Authorization header
    
    Returns:
        Dictionary containing user information (uid, email, etc.)
    
    Raises:
        HTTPException: If token is invalid or expired
    """
    token = credentials.credentials
    
    try:
        # Verify the Firebase ID token
        decoded_token = firebase_auth.verify_id_token(token)
        return decoded_token
    except firebase_auth.InvalidIdTokenError:
        logger.warning("Invalid Firebase token provided")
        raise HTTPException(status_code=401, detail="Invalid authentication token")
    except firebase_auth.ExpiredIdTokenError:
        logger.warning("Expired Firebase token provided")
        raise HTTPException(status_code=401, detail="Token has expired")
    except Exception as e:
        logger.error("Error verifying token: %s", e)
        raise HTTPException(status_code=401, detail="Authentication failed")


def create_user(email: str, password: str):
    """
    Create a new Firebase user.
    
    Args:
        email: User email address
        password: User password
    
    Returns:
        UserRecord object from Firebase
    
    Raises:
        HTTPException: If user creation fails
    """
    try:
        user = firebase_auth.create_user(
            email=email,
            password=password,
            email_verified=False
        )
        logger.info("Created new user: %s (uid: %s)", email, user.uid)
        return user
    except firebase_auth.EmailAlreadyExistsError:
        logger.warning("Attempted to create user with existing email: %s", email)
        raise HTTPException(status_code=400, detail="Email already exists")
    except Exception as e:
        logger.error("Error creating user: %s", e)
        raise HTTPException(status_code=400, detail=f"Failed to create user: {str(e)}")