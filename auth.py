import hashlib
import hmac
import secrets

def hash_password(password: str) -> str:
    """رمز عبور رو hash می‌کنه"""
    salt = secrets.token_hex(16)
    password_hash = hashlib.sha256((salt + password).encode()).hexdigest()
    return f"{salt}${password_hash}"

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """بررسی می‌کنه رمز عبور درسته یا نه"""
    try:
        salt, saved_hash = hashed_password.split("$", 1)
    except ValueError:
        return False

    password_hash = hashlib.sha256((salt + plain_password).encode()).hexdigest()
    return hmac.compare_digest(password_hash, saved_hash)
