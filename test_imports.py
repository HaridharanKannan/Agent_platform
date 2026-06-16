"""Quick integration checks — run before starting the server."""
import sys
sys.path.insert(0, ".")

from config import settings
print(f"Config loaded: {settings.server.title}")

from database.init_db import get_db_path
print(f"DB path: {get_db_path()}")

from auth.jwt_manager import jwt_manager
tok = jwt_manager.create_token(1, "test", "admin", "sess-1")
payload = jwt_manager.verify_token(tok)
assert payload and payload["username"] == "test"
print("JWT OK")

from auth.permissions import permission_manager
assert permission_manager.has_permission("admin", "tools:shell:execute")
assert not permission_manager.has_permission("viewer", "tools:shell:execute")
print("Permissions OK")

from models.model_router import model_router
m = model_router.route("write a python function to sort a list")
print(f"Model routing: coding -> {m}")

from rag.chunking import chunk_text
chunks = chunk_text("Hello world. " * 100, chunk_size=100, overlap=20)
assert len(chunks) > 1
print(f"Chunking OK: {len(chunks)} chunks")

print("\nAll checks passed!")
