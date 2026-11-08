import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import numpy as np
from passlib.context import CryptContext
from jose import JWTError, jwt
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from backend.app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def _get_jwt_secret() -> str:
    secret = settings.JWT_SECRET_KEY
    if not secret or len(secret.strip()) < 16:
        raise RuntimeError("Cấu hình bảo mật lỗi: JWT_SECRET_KEY chưa được cấu hình hoặc quá ngắn trong file môi trường.")
    return secret.strip()

def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    secret = _get_jwt_secret()
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": secrets.token_hex(16)
    })
    encoded_jwt = jwt.encode(to_encode, secret, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        secret = _get_jwt_secret()
        payload = jwt.decode(token, secret, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except (JWTError, RuntimeError):
        return None

def generate_random_token(length: int = 32) -> str:
    return secrets.token_urlsafe(length)

def generate_otp_code(digits: int = 6) -> str:
    return "".join(secrets.choice("0123456789") for _ in range(digits))

def hash_otp(otp: str) -> str:
    """Hash OTP sử dụng SHA-256 HMAC với secret key hệ thống"""
    secret = _get_jwt_secret()
    key = secret.encode("utf-8")
    return hmac.new(key, otp.encode("utf-8"), hashlib.sha256).hexdigest()

def verify_otp_hash(plain_otp: str, hashed_otp: str) -> bool:
    expected = hash_otp(plain_otp)
    return hmac.compare_digest(expected, hashed_otp)

# --- Mã hóa an toàn vector đặc trưng khuôn mặt (AES-256 GCM) ---

def _get_encryption_key() -> bytes:
    key_hex = settings.EMBEDDING_ENCRYPTION_KEY
    if not key_hex or len(key_hex.strip()) == 0:
        raise RuntimeError("Cấu hình bảo mật lỗi: EMBEDDING_ENCRYPTION_KEY chưa được thiết lập trong file môi trường.")
    try:
        key_bytes = bytes.fromhex(key_hex.strip())
        if len(key_bytes) == 32:
            return key_bytes
    except ValueError:
        pass
    if len(key_hex.strip().encode("utf-8")) == 32:
        return key_hex.strip().encode("utf-8")
    raise RuntimeError("Cấu hình bảo mật lỗi: EMBEDDING_ENCRYPTION_KEY phải là chuỗi hex 32-byte (64 ký tự hex) hoặc 32 ký tự hợp lệ.")

def encrypt_face_embedding(embedding: np.ndarray) -> bytes:
    """Mã hóa numpy array 512-dim embedding thành bytes nhị phân an toàn với AES-256 GCM"""
    data_bytes = embedding.astype(np.float32).tobytes()
    key = _get_encryption_key()
    iv = secrets.token_bytes(12)  # GCM 96-bit IV
    encryptor = Cipher(
        algorithms.AES(key),
        modes.GCM(iv),
        backend=default_backend()
    ).encryptor()
    ciphertext = encryptor.update(data_bytes) + encryptor.finalize()
    # Format: IV (12 bytes) + TAG (16 bytes) + CIPHERTEXT
    return iv + encryptor.tag + ciphertext

def decrypt_face_embedding(encrypted_bytes: bytes) -> np.ndarray:
    """Giải mã template sinh trắc học thành numpy array float32 512 chiều"""
    if len(encrypted_bytes) < 28:
        raise ValueError("Dữ liệu template sinh trắc học không hợp lệ")
    iv = encrypted_bytes[:12]
    tag = encrypted_bytes[12:28]
    ciphertext = encrypted_bytes[28:]
    key = _get_encryption_key()
    decryptor = Cipher(
        algorithms.AES(key),
        modes.GCM(iv, tag),
        backend=default_backend()
    ).decryptor()
    data_bytes = decryptor.update(ciphertext) + decryptor.finalize()
    return np.frombuffer(data_bytes, dtype=np.float32)
