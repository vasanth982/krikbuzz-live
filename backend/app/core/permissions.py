from fastapi import HTTPException, status

ROLE_FAN = "fan"
ROLE_ADMIN = "admin"


def require_role(user_role: str, required_role: str) -> None:
    if user_role != required_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient permissions: {required_role} role required.",
        )

