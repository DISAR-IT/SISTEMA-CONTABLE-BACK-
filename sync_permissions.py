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
        
        # Track unique tags to add default permissions later
        unique_tags = set()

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
                if tag:
                    unique_tags.add(tag)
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
        
        # Add default permissions for Download and Reports for each module
        for tag in unique_tags:
            # Download permission
            download_code = f"{tag}:DOWNLOAD"
            download_name = f"{tag.capitalize()} Descargar"
            print(f"Processing default: {download_code}")
            await rbac.upsert_permission(
                code=download_code,
                name=download_name,
                description=f"Permiso de descarga para {tag}",
                tag=tag,
                method="DOWNLOAD",
                path=None,
                is_system=True,
            )
            created_or_updated += 1

            # Report permission
            report_code = f"{tag}:REPORTS"
            report_name = f"{tag.capitalize()} Reportes"
            print(f"Processing default: {report_code}")
            await rbac.upsert_permission(
                code=report_code,
                name=report_name,
                description=f"Permiso de reportes para {tag}",
                tag=tag,
                method="REPORTS",
                path=None,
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
