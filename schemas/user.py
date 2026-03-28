from pydantic import BaseModel, EmailStr
from models.user import Role

class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    role: Role
    is_active: bool

    class Config:
        from_attributes = True
