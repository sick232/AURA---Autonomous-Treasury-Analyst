"""
Authentication Service for Aura Treasury Analyst
Handles user registration, login, and session management with MongoDB
"""

import os
import hashlib
import secrets
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

# MongoDB connection
MONGODB_URI = os.getenv("MONGODB_URI")
LOCAL_AUTH_STORE_PATH = os.path.join(os.path.dirname(__file__), "local_auth_store.json")


def _load_local_auth_store() -> Dict[str, Any]:
    """Load local auth data from disk when DB is unavailable."""
    if not os.path.exists(LOCAL_AUTH_STORE_PATH):
        return {"users": [], "sessions": []}

    try:
        with open(LOCAL_AUTH_STORE_PATH, "r", encoding="utf-8") as file:
            data = json.load(file)
            if "users" not in data:
                data["users"] = []
            if "sessions" not in data:
                data["sessions"] = []
            return data
    except Exception:
        # Keep startup resilient even if file is malformed.
        return {"users": [], "sessions": []}


def _save_local_auth_store(data: Dict[str, Any]) -> None:
    """Persist local auth data to disk."""
    with open(LOCAL_AUTH_STORE_PATH, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


def _is_local_auth_mode() -> bool:
    return users_collection is None or sessions_collection is None

# Initialize MongoDB client with manual fallback for unreliable DNS
client = None
users_collection = None
sessions_collection = None

if MONGODB_URI:
    try:
        print("Connecting to MongoDB...")

        # Try standard connection first
        client = MongoClient(
            MONGODB_URI,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000
        )
        # Force a connection check
        client.admin.command("ping")
        print("MongoDB connected successfully")

        db = client.aura_treasury
        users_collection = db.users
        sessions_collection = db.sessions

    except Exception as initial_error:
        print(f"MongoDB connection failed: {initial_error}")

        # Fallback to hardcoded shard addresses if SRV fails (common on Render)
        if "mongodb+srv://" in MONGODB_URI and "cluster0.mudye3a.mongodb.net" in MONGODB_URI:
            print("Attempting fallback to direct shard connection...")
            try:
                parts = MONGODB_URI.split("@")
                if len(parts) > 1:
                    creds = parts[0].split("//")[1]

                    fallback_uri = (
                        f"mongodb://{creds}@"
                        "ac-is111og-shard-00-00.mudye3a.mongodb.net:27017,"
                        "ac-is111og-shard-00-01.mudye3a.mongodb.net:27017,"
                        "ac-is111og-shard-00-02.mudye3a.mongodb.net:27017/"
                        "aura_treasury?ssl=true&replicaSet=atlas-28170096f3fb143d-shard-0&authSource=admin&retryWrites=true&w=majority"
                    )

                    client = MongoClient(
                        fallback_uri,
                        serverSelectionTimeoutMS=10000,
                        connectTimeoutMS=10000
                    )
                    db = client.aura_treasury
                    users_collection = db.users
                    sessions_collection = db.sessions

                    client.admin.command("ping")
                    print("MongoDB connected successfully using fallback URI")
                else:
                    client = None
                    users_collection = None
                    sessions_collection = None
            except Exception as fallback_error:
                print(f"MongoDB fallback failed: {fallback_error}")
                client = None
                users_collection = None
                sessions_collection = None
        else:
            client = None
            users_collection = None
            sessions_collection = None
else:
    print("MONGODB_URI not set. Using local auth store.")

def ensure_indexes():
    """Create indexes if they don't exist - called lazily"""
    if _is_local_auth_mode():
        return True
        
    try:
        users_collection.create_index("email", unique=True)
        sessions_collection.create_index("token", unique=True)
        # Test connection
        client.admin.command("ping")
        print("MongoDB connected and indexes created")
        return True
    except Exception as e:
        print(f"MongoDB connection warning: {e}")
        return False

def hash_password(password: str, salt: str = None) -> tuple:
    """Hash password with salt"""
    if salt is None:
        salt = secrets.token_hex(16)
    
    # Use SHA-256 with salt
    password_hash = hashlib.sha256(f"{password}{salt}".encode()).hexdigest()
    return password_hash, salt

def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    """Verify password against stored hash"""
    password_hash, _ = hash_password(password, salt)
    return password_hash == stored_hash



def create_session(user_email: str) -> str:
    """Create a new session token for user"""
    try:
        # Generate secure session token
        session_token = secrets.token_urlsafe(32)
        
        # Store session with expiration (24 hours)
        expiration = datetime.now() + timedelta(hours=24)
        
        if _is_local_auth_mode():
            store = _load_local_auth_store()
            store["sessions"] = [s for s in store["sessions"] if s.get("token") != session_token]
            store["sessions"].append({
                "token": session_token,
                "email": user_email,
                "created_at": datetime.now().isoformat(),
                "expires_at": expiration.isoformat()
            })
            _save_local_auth_store(store)
        else:
            sessions_collection.insert_one({
                "token": session_token,
                "email": user_email,
                "created_at": datetime.now(),
                "expires_at": expiration
            })
        
        return session_token
    except Exception as e:
        print(f"Create session error: {e}")
        raise

def validate_session(session_token: str) -> Optional[str]:
    """Validate session token and return user email if valid"""
    try:
        if _is_local_auth_mode():
            store = _load_local_auth_store()
            session = next((s for s in store["sessions"] if s.get("token") == session_token), None)
        else:
            session = sessions_collection.find_one({"token": session_token})
        
        if not session:
            return None
        
        # Check if session has expired
        expires_at = session.get("expires_at")
        if isinstance(expires_at, str):
            expires_at = datetime.fromisoformat(expires_at)

        if datetime.now() > expires_at:
            # Remove expired session
            if _is_local_auth_mode():
                store = _load_local_auth_store()
                store["sessions"] = [s for s in store["sessions"] if s.get("token") != session_token]
                _save_local_auth_store(store)
            else:
                sessions_collection.delete_one({"token": session_token})
            return None
        
        return session["email"]
    except Exception as e:
        print(f"Validate session error: {e}")
        return None

def register_user(email: str, password: str, name: str) -> Dict[str, Any]:
    """
    Register a new user
    Returns: dict with success status and message
    """
    try:
        # Ensure indexes are created
        ensure_indexes()
        
        # Validate email format
        if '@' not in email or '.' not in email:
            return {
                "success": False,
                "message": "Invalid email format"
            }
        
        # Validate password strength
        if len(password) < 8:
            return {
                "success": False,
                "message": "Password must be at least 8 characters long"
            }
        
        # Hash password
        password_hash, salt = hash_password(password)

        if _is_local_auth_mode():
            store = _load_local_auth_store()
            if any(user.get("email") == email for user in store["users"]):
                return {
                    "success": False,
                    "message": "Email already registered"
                }

            store["users"].append({
                "name": name,
                "email": email,
                "password_hash": password_hash,
                "salt": salt,
                "created_at": datetime.now().isoformat(),
                "last_login": None
            })
            _save_local_auth_store(store)
        else:
            # Check if user already exists
            if users_collection.find_one({"email": email}):
                return {
                    "success": False,
                    "message": "Email already registered"
                }

            # Create user record
            users_collection.insert_one({
                "name": name,
                "email": email,
                "password_hash": password_hash,
                "salt": salt,
                "created_at": datetime.now(),
                "last_login": None
            })
        
        return {
            "success": True,
            "message": "User registered successfully"
        }
    except DuplicateKeyError:
        return {
            "success": False,
            "message": "Email already registered"
        }
    except Exception as e:
        print(f"Registration error: {e}")
        return {
            "success": False,
            "message": "Registration failed. Please try again later."
        }

def login_user(email: str, password: str) -> Dict[str, Any]:
    """
    Login user and create session
    Returns: dict with success status, message, and session token
    """
    try:
        # Check if user exists
        if _is_local_auth_mode():
            store = _load_local_auth_store()
            user = next((u for u in store["users"] if u.get("email") == email), None)
        else:
            user = users_collection.find_one({"email": email})
        
        if not user:
            return {
                "success": False,
                "message": "Invalid email or password",
                "error_code": "USER_NOT_FOUND" 
            }
        
        # Verify password safely
        if "password_hash" not in user or "salt" not in user:
            return {
                "success": False,
                "message": "User data corrupted",
                "error_code": "DATA_CORRUPTION"
            }
            
        if not verify_password(password, user["password_hash"], user["salt"]):
            return {
                "success": False,
                "message": "Invalid email or password",
                "error_code": "INVALID_CREDENTIALS"
            }
        
        # Update last login safely
        try:
            if _is_local_auth_mode():
                store = _load_local_auth_store()
                for local_user in store["users"]:
                    if local_user.get("email") == email:
                        local_user["last_login"] = datetime.now().isoformat()
                        break
                _save_local_auth_store(store)
            else:
                users_collection.update_one(
                    {"email": email},
                    {"$set": {"last_login": datetime.now()}}
                )
        except Exception as update_error:
            print(f"Update last_login failed: {update_error}")
            # Continue login even if update fails
        
        # Create session
        try:
            session_token = create_session(email)
        except Exception as session_error:
             print(f"Session creation failed: {session_error}")
             return {
                "success": False,
                "message": "Session creation failed",
                "error_code": "SESSION_ERROR"
            }
        
        return {
            "success": True,
            "message": "Login successful",
            "session_token": session_token,
            "user": {
                "name": user.get("name", "User"),
                "email": user["email"]
            }
        }
    except Exception as e:
        print(f"Login error (Internal): {e}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "message": f"Login process error: {str(e)}",
            "error_code": "INTERNAL_ERROR"
        }

def logout_user(session_token: str) -> Dict[str, Any]:
    """
    Logout user by invalidating session
    """
    try:
        if _is_local_auth_mode():
            store = _load_local_auth_store()
            store["sessions"] = [s for s in store["sessions"] if s.get("token") != session_token]
            _save_local_auth_store(store)
        else:
            sessions_collection.delete_one({"token": session_token})
        return {
            "success": True,
            "message": "Logged out successfully"
        }
    except Exception as e:
        print(f"Logout error: {e}")
        return {
            "success": False,
            "message": "Logout failed"
        }

def get_user_info(session_token: str) -> Optional[Dict[str, Any]]:
    """
    Get user information from session token
    """
    try:
        email = validate_session(session_token)
        
        if not email:
            return None
        
        if _is_local_auth_mode():
            store = _load_local_auth_store()
            user = next((u for u in store["users"] if u.get("email") == email), None)
        else:
            user = users_collection.find_one({"email": email})
        
        if not user:
            return None
        
        created_at = user.get("created_at")
        if isinstance(created_at, datetime):
            created_at = created_at.isoformat()

        last_login = user.get("last_login")
        if isinstance(last_login, datetime):
            last_login = last_login.isoformat()

        return {
            "name": user.get("name", "User"),
            "email": user["email"],
            "created_at": created_at,
            "last_login": last_login
        }
    except Exception as e:
        print(f"Get user info error: {e}")
        return None
