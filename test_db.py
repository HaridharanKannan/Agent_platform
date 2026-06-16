"""Test database init and session creation."""
import asyncio
import sys
sys.path.insert(0, ".")

async def main():
    from database.init_db import init_database
    await init_database()
    print("Database init OK")

    from auth.auth import auth_manager
    await auth_manager.seed_users()
    print("Seed users OK")

    users = await auth_manager.list_users()
    print(f"Users in DB: {[u['username'] for u in users]}")

    user = await auth_manager.authenticate("admin", "admin123")
    assert user and user["role"] == "admin", f"Auth failed: {user}"
    print(f"Auth OK: {user['username']} ({user['role']})")

    from sessions.session_manager import session_manager
    session = await session_manager.create_session(user)
    assert session["session_id"]
    print(f"Session created: {session['session_id'][:16]}...")

    retrieved = await session_manager.get_session(session["session_id"])
    assert retrieved and retrieved["username"] == "admin"
    print("Session retrieval OK")

    count = await session_manager.count_active_sessions()
    print(f"Active sessions: {count}")

    print("\nAll DB tests passed!")

asyncio.run(main())
