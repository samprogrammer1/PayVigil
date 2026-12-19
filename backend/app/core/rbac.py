from enum import StrEnum


class RoleName(StrEnum):
    """Standard organization roles."""

    OWNER = "owner"
    ADMIN = "admin"
    DEVELOPER = "developer"
    FINANCE_MANAGER = "finance_manager"
    FINANCE_ANALYST = "finance_analyst"
    VIEWER = "viewer"


class Permission(StrEnum):
    """Fine-grained backend permissions."""

    ORG_READ = "org:read"
    ORG_UPDATE = "org:update"
    ORG_MANAGE_MEMBERS = "org:manage_members"

    API_KEY_READ = "api_key:read"
    API_KEY_CREATE = "api_key:create"
    API_KEY_REVOKE = "api_key:revoke"

    TRANSACTION_READ = "transaction:read"
    TRANSACTION_WRITE = "transaction:write"

    WEBHOOK_READ = "webhook:read"
    WEBHOOK_WRITE = "webhook:write"

    RECONCILIATION_READ = "reconciliation:read"
    RECONCILIATION_WRITE = "reconciliation:write"

    AI_INVESTIGATE = "ai:investigate"
    AUDIT_READ = "audit:read"


ROLE_PERMISSIONS: dict[RoleName, set[Permission]] = {
    RoleName.OWNER: set(Permission),
    RoleName.ADMIN: {
        Permission.ORG_READ,
        Permission.ORG_UPDATE,
        Permission.ORG_MANAGE_MEMBERS,
        Permission.API_KEY_READ,
        Permission.API_KEY_CREATE,
        Permission.API_KEY_REVOKE,
        Permission.TRANSACTION_READ,
        Permission.TRANSACTION_WRITE,
        Permission.WEBHOOK_READ,
        Permission.WEBHOOK_WRITE,
        Permission.RECONCILIATION_READ,
        Permission.RECONCILIATION_WRITE,
        Permission.AI_INVESTIGATE,
        Permission.AUDIT_READ,
    },
    RoleName.DEVELOPER: {
        Permission.ORG_READ,
        Permission.API_KEY_READ,
        Permission.API_KEY_CREATE,
        Permission.TRANSACTION_READ,
        Permission.TRANSACTION_WRITE,
        Permission.WEBHOOK_READ,
        Permission.WEBHOOK_WRITE,
        Permission.AI_INVESTIGATE,
    },
    RoleName.FINANCE_MANAGER: {
        Permission.ORG_READ,
        Permission.TRANSACTION_READ,
        Permission.RECONCILIATION_READ,
        Permission.RECONCILIATION_WRITE,
        Permission.AI_INVESTIGATE,
        Permission.AUDIT_READ,
    },
    RoleName.FINANCE_ANALYST: {
        Permission.ORG_READ,
        Permission.TRANSACTION_READ,
        Permission.RECONCILIATION_READ,
        Permission.AI_INVESTIGATE,
    },
    RoleName.VIEWER: {
        Permission.ORG_READ,
        Permission.TRANSACTION_READ,
        Permission.WEBHOOK_READ,
        Permission.RECONCILIATION_READ,
    },
}


def has_permission(role_name: str, permission: Permission) -> bool:
    """Check whether a role grants the requested permission."""
    try:
        role = RoleName(role_name)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(role, set())
