from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from core.security import create_access_token, get_password_hash, verify_password
from core.database import get_db
from models.user import User
from schemas.user import UserCreate
from services.email_service import send_new_user_alert

router = APIRouter()

@router.post("/signup")
async def signup(user: UserCreate, db: AsyncSession = Depends(get_db)):
    query = select(User).where(User.email == user.email)
    result = await db.execute(query)
    existing_user = result.scalars().first()
    
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
        
    hashed_pw = get_password_hash(user.password)
    new_user = User(email=user.email, hashed_password=hashed_pw, role="user")
    db.add(new_user)
    await db.commit()
    
    # Send Async Alert
    await send_new_user_alert(user.email)
    return {"message": "User created successfully"}

@router.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    query = select(User).where(User.email == form_data.username)
    result = await db.execute(query)
    db_user = result.scalars().first()
    
    if not db_user or not verify_password(form_data.password, db_user.hashed_password):
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    
    access_token = create_access_token(data={"sub": db_user.email, "role": db_user.role})
    return {"access_token": access_token, "token_type": "bearer"}

from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from core.config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)):
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=401, detail="Invalid token")        
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    query = select(User).where(User.email == email)
    result = await db.execute(query)
    db_user = result.scalars().first()
    
    if not db_user:
        raise HTTPException(status_code=401, detail="User not found")
        
    return db_user

@router.get("/user")
async def get_user_info(current_user: User = Depends(get_current_user)):
    return {"success": True, "user": {"email": current_user.email, "role": current_user.role, "name": "User"}}
