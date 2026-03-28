import asyncio
from core.security import get_password_hash
from core.database import AsyncSessionLocal
from models.user import User
async def seed():
  async with AsyncSessionLocal() as session:
    session.add(User(email='piyushmaurya132@gmail.com', hashed_password=get_password_hash('12345678'), role='user'))
    await session.commit()
asyncio.run(seed())
