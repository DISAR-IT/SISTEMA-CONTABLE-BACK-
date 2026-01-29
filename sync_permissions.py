import asyncio
import sys
import os

# Ensure the app directory is in the python path
sys.path.append(os.getcwd())

from app.main import app
from app.core.database import AsyncSessionLocal
from app.services.rbac_service import RBACService
from typing import List, Optional

async def sync_permissions():
    """
    Sync all API routes to the permissions table.
    """
    print("Starting permission sync...")
    async with AsyncSessionLocal() as session:
        rbac = RBACService(session)
        created_or_updated = 0
        
        # Iterate over all routes in the FastAPI app
        for route in app.routes:
            methods: List[str] = getattr(route, "methods", []) or []
            path: Optional[str] = getattr(route, "path", None)
            
            if not path or not methods:
                continue
            
            # Skip auth and utility routes
            if path.startswith("/api/v1/auth") or path in ("/", "/health"):
                continue
            
            tag = None
            try:
                tag_list = getattr(route, "tags", []) or []
                tag = tag_list[0] if tag_list else None
            except Exception:
                tag = None
            
            for method in methods:
                if method in {"HEAD", "OPTIONS"}:
                    continue
                
                # Construct consistent permission code
                code = ":".join(filter(None, [tag or "api", method.upper(), path]))
                name_str = f"{(tag or 'api').capitalize()} {method.upper()} {path}"
                
                print(f"Processing: {code}")
                
                await rbac.upsert_permission(
                    code=code,
                    name=name_str,
                    description=name_str,
                    tag=tag,
                    method=method,
                    path=path,
                    is_system=True,
                )
                created_or_updated += 1
        
        print(f"Successfully synced {created_or_updated} permissions.")

if __name__ == "__main__":
    try:
        asyncio.run(sync_permissions())
    except KeyboardInterrupt:
        print("\nSync cancelled.")
    except Exception as e:
        print(f"Error during sync: {e}")
