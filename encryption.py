"""
encryption.py — Fernet symmetric encryption for API key storage.

How it works:
1. On first run, a Fernet key is auto-generated and saved to .env
2. All API keys are encrypted before storing in SQLite
3. Keys are decrypted only when needed for API calls (never logged)
"""

import os
from pathlib import Path
from cryptography.fernet import Fernet
from dotenv import load_dotenv, set_key

# Load .env from project root (only works locally, not on Vercel)
ENV_PATH = Path(__file__).parent / ".env"
IS_VERCEL = os.environ.get("VERCEL", "")


def _ensure_env_file():
    """Create .env file if it doesn't exist (local only)."""
    if not IS_VERCEL and not ENV_PATH.exists():
        ENV_PATH.touch()


def get_or_create_encryption_key() -> bytes:
    """
    Retrieve the encryption key from environment or .env file.
    
    Container/K8s/Vercel: reads ENCRYPTION_KEY from environment variables first.
    Locally: reads from .env, or generates and saves a new one.
    
    Returns:
        bytes: The Fernet encryption key
    """
    # Check process environment first (Docker, Kubernetes Secret, CI, etc.)
    env_key = os.environ.get("ENCRYPTION_KEY")
    if env_key:
        return env_key.encode()

    # On Vercel, only use environment variables
    if IS_VERCEL:
        key = os.environ.get("ENCRYPTION_KEY")
        if not key:
            # Generate a temporary key for demo (data won't persist anyway)
            key = Fernet.generate_key().decode()
            os.environ["ENCRYPTION_KEY"] = key
            print("[Encryption] Generated ephemeral key (set ENCRYPTION_KEY env var for persistence)")
        return key.encode()
    
    # Local: use .env file
    _ensure_env_file()
    load_dotenv(ENV_PATH, override=True)
    
    key = os.getenv("ENCRYPTION_KEY")
    
    if not key:
        # Generate a new Fernet key (URL-safe base64-encoded 32-byte key)
        key = Fernet.generate_key().decode()
        set_key(str(ENV_PATH), "ENCRYPTION_KEY", key)
        print(f"[Encryption] Generated new encryption key → saved to .env")
    
    return key.encode()


# Initialize the Fernet cipher
_encryption_key = get_or_create_encryption_key()
_cipher = Fernet(_encryption_key)


def encrypt_api_key(plain_key: str) -> str:
    """
    Encrypt an API key string.
    
    Args:
        plain_key: The raw API key to encrypt
        
    Returns:
        str: The encrypted key as a string (safe for database storage)
    """
    encrypted = _cipher.encrypt(plain_key.encode())
    return encrypted.decode()


def decrypt_api_key(encrypted_key: str) -> str:
    """
    Decrypt an encrypted API key.
    
    Args:
        encrypted_key: The encrypted key string from the database
        
    Returns:
        str: The original API key
    """
    decrypted = _cipher.decrypt(encrypted_key.encode())
    return decrypted.decode()


def mask_api_key(plain_key: str) -> str:
    """
    Mask an API key for safe display (e.g., "sk-proj-...x4Bf").
    Shows first 7 and last 4 characters.
    
    Args:
        plain_key: The raw API key
        
    Returns:
        str: The masked key
    """
    if len(plain_key) <= 11:
        return plain_key[:3] + "..." + plain_key[-2:]
    return plain_key[:7] + "..." + plain_key[-4:]
