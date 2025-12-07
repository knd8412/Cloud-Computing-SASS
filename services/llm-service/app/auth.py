from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

import firebase_admin
from firebase_admin import credentials, auth as firebase_auth

security = HTTPBearer()


def _init_firebase():
    """
    Ensure Firebase Admin SDK is initialised.
    Uses firebase-key.json in the current folder.
    """
    if not firebase_admin._apps:
        cred = credentials.Certificate("firebase-key.json")
        firebase_admin.initialize_app(cred)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    _init_firebase()
    token = credentials.credentials

    try:
        decoded = firebase_auth.verify_id_token(token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

    # decoded is a dict with fields like uid, email, etc.
    return decoded


def create_user(email: str, password: str):
    """
    Helper to create a new Firebase Auth user.
    """
    _init_firebase()
    return firebase_auth.create_user(email=email, password=password)
