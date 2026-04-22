"""
Fernet symmetric encryption for DB credentials at rest.

FERNET_KEY must be set in .env — generate once:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

WARNING: Never change FERNET_KEY after storing credentials.
"""
import os
import logging
from cryptography.fernet import Fernet
from app.core.config import settings

logger = logging.getLogger(__name__)

# Singleton — created once so encrypt + decrypt always use the same key
_fernet: Fernet | None = None


def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is not None:
        return _fernet

    key = settings.FERNET_KEY or os.environ.get("FERNET_KEY", "")
    if not key:
        key = Fernet.generate_key().decode()
        logger.warning(
            "FERNET_KEY not set — using ephemeral key. "
            "Stored credentials will not survive a server restart. "
            "Set FERNET_KEY in .env for production."
        )

    _fernet = Fernet(key.encode() if isinstance(key, str) else key)
    return _fernet


def encrypt_credential(plaintext: str) -> str:
    """Encrypt a DB password for storage."""
    if not plaintext:
        return ""
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_credential(token: str) -> str:
    """Decrypt a stored DB password for use at query time."""
    if not token:
        return ""
    try:
        return _get_fernet().decrypt(token.encode()).decode()
    except Exception as e:
        logger.error("Credential decryption failed — is FERNET_KEY correct? %s", e)
        raise ValueError("Credential decryption failed. Check FERNET_KEY in .env.") from e
