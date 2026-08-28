"""Quick import test for conversation models."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_import.db"

from app.main import app
from app.database import engine, Base
from app.models import User, Conversation, Message, Attachment
import asyncio

async def test():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    
    # Verify tables exist
    async with engine.begin() as conn:
        result = await conn.run_sync(
            lambda sync_conn: sync_conn.execute(
                __import__('sqlalchemy').text("SELECT name FROM sqlite_master WHERE type='table'")
            ).fetchall()
        )
        tables = [r[0] for r in result]
        print(f"Tables: {tables}")
        assert 'conversations' in tables, "conversations table missing"
        assert 'messages' in tables, "messages table missing"
        assert 'attachments' in tables, "attachments table missing"
        assert 'users' in tables, "users table missing"
    
    print("[PASS] All models imported and tables created")

if __name__ == "__main__":
    asyncio.run(test())
    # cleanup
    try: os.remove("./test_import.db")
    except: pass
