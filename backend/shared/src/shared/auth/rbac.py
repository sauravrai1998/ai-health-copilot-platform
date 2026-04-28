"""
RBAC (Role-Based Access Control) middleware and decorators.
Enforces permission checks at the API route level.
"""
from enum import Enum
from functools import wraps
from typing import Callable

from fastapi import HTTPException, Request, status


class Role(str, Enum):
    PATIENT = "patient"
    PROVIDER = "provider"
    ADMIN = "admin"
    SUPERADMIN = "superadmin"


class Permission(str, Enum):
    # Health Records
    READ_OWN_RECORDS = "read:own_records"
    WRITE_OWN_VITALS = "write:own_vitals"
    READ_PATIENT_RECORDS = "read:patient_records"
    WRITE_PATIENT_RECORDS = "write:patient_records"

    # AI Features
    USE_AI_FEATURES = "use:ai_features"
    MANAGE_AI_PROMPTS = "manage:ai_prompts"

    # Admin
    READ_AUDIT_LOGS = "read:audit_logs"
    MANAGE_USERS = "manage:users"
    MANAGE_SYSTEM = "manage:system"

    # Notifications
    SEND_NOTIFICATIONS = "send:notifications"


# Role → Permission mapping
ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.PATIENT: {
        Permission.READ_OWN_RECORDS,
        Permission.WRITE_OWN_VITALS,
        Permission.USE_AI_FEATURES,
    },
    Role.PROVIDER: {
        Permission.READ_PATIENT_RECORDS,
        Permission.USE_AI_FEATURES,
        Permission.SEND_NOTIFICATIONS,
    },
    Role.ADMIN: {
        Permission.READ_PATIENT_RECORDS,
        Permission.READ_AUDIT_LOGS,
        Permission.MANAGE_USERS,
        Permission.MANAGE_AI_PROMPTS,
        Permission.SEND_NOTIFICATIONS,
    },
    Role.SUPERADMIN: {p for p in Permission},  # All permissions
}


def get_permissions_for_role(role: str) -> set[Permission]:
    """Get all permissions for a given role."""
    try:
        return ROLE_PERMISSIONS[Role(role)]
    except (ValueError, KeyError):
        return set()


def require_permissions(*required: Permission):
    """
    FastAPI dependency that checks if the current user has required permissions.

    Usage:
        @router.get("/admin/users")
        async def list_users(
            _auth=Depends(require_permissions(Permission.MANAGE_USERS))
        ):
            ...
    """
    async def checker(request: Request):
        user = getattr(request.state, "user", None)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )

        user_role = user.get("role", "")
        user_permissions = get_permissions_for_role(user_role)

        missing = set(required) - user_permissions
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permissions: {[p.value for p in missing]}",
            )

        return user

    return checker


def require_role(*roles: Role):
    """
    FastAPI dependency that checks if the current user has one of the required roles.
    Simpler than permission-based checks for role-gated endpoints.
    """
    async def checker(request: Request):
        user = getattr(request.state, "user", None)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )

        user_role = user.get("role", "")
        if user_role not in [r.value for r in roles]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {[r.value for r in roles]}",
            )

        return user

    return checker


def require_self_or_role(*roles: Role):
    """
    Checks that the user is accessing their own resource OR has an elevated role.
    Used for endpoints like GET /users/{id}/profile where patients can only
    access their own profile, but admins can access any.
    """
    async def checker(request: Request, user_id: str):
        user = getattr(request.state, "user", None)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )

        is_self = user.get("sub") == user_id
        has_role = user.get("role", "") in [r.value for r in roles]

        if not is_self and not has_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: not resource owner and insufficient role",
            )

        return user

    return checker
