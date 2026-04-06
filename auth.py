from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from passlib.context import CryptContext
from datetime import datetime, timedelta
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr
from typing import Optional
import os

# Security Configuration
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-this-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__truncate_error=False)
security = HTTPBearer()


# Pydantic Models
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str
    user: dict


class TokenData(BaseModel):
    email: Optional[str] = None


class UserInDB(BaseModel):
    email: str
    full_name: str
    hashed_password: str
    created_at: datetime
    is_active: bool = True


# FIXED: Password Hashing Functions with bcrypt 72-byte limit handling
def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    try:
        # Truncate password to 72 bytes (bcrypt limit)
        # Convert to bytes, truncate, then back to string
        password_bytes = plain_password.encode('utf-8')[:72]
        truncated_password = password_bytes.decode('utf-8', errors='ignore')
        
        return pwd_context.verify(truncated_password, hashed_password)
    except Exception as e:
        print(f"❌ Password verification error: {e}")
        import traceback
        traceback.print_exc()
        return False


def get_password_hash(password: str) -> str:
    """Hash a password"""
    try:
        # Truncate password to 72 bytes (bcrypt limit)
        # Convert to bytes, truncate, then back to string
        password_bytes = password.encode('utf-8')[:72]
        truncated_password = password_bytes.decode('utf-8', errors='ignore')
        
        return pwd_context.hash(truncated_password)
    except Exception as e:
        print(f"❌ Password hashing error: {e}")
        import traceback
        traceback.print_exc()
        raise


# JWT Token Functions
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Verify JWT token and return email"""
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
        return email
    except JWTError as e:
        print(f"❌ JWT verification error: {e}")
        raise credentials_exception


# ============================================
# TESTING FUNCTIONS
# ============================================

def test_password_functions():
    """Test password hashing and verification"""
    print("\n" + "="*60)
    print("🧪 Testing Password Functions")
    print("="*60)
    
    test_passwords = [
        "short",
        "TestPassword123",
        "A" * 50,
        "A" * 100,  # Longer than 72 bytes
        "🔐Unicode密码Test",  # Unicode characters
    ]
    
    for password in test_passwords:
        print(f"\n📝 Testing: {password[:20]}...")
        print(f"   Length: {len(password)} chars, {len(password.encode('utf-8'))} bytes")
        
        try:
            # Hash
            hashed = get_password_hash(password)
            print(f"   ✅ Hashed successfully")
            
            # Verify correct password
            if verify_password(password, hashed):
                print(f"   ✅ Verification: PASS")
            else:
                print(f"   ❌ Verification: FAIL")
            
            # Verify wrong password
            if not verify_password(password + "wrong", hashed):
                print(f"   ✅ Wrong password rejected")
            else:
                print(f"   ❌ Wrong password accepted")
                
        except Exception as e:
            print(f"   ❌ Error: {e}")
    
    print("\n" + "="*60 + "\n")


if __name__ == "__main__":
    test_password_functions()