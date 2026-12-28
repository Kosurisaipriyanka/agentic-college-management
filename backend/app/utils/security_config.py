"""Production configuration validation helpers."""


def validate_jwt_secret(secret: str | None) -> str:
    value = (secret or "").strip()
    if len(value) < 32:
        raise RuntimeError("JWT_SECRET_KEY must contain at least 32 characters. Generate a new random secret.")
    lowered = value.lower()
    if any(marker in lowered for marker in ("replace-with", "change-me", "your-secret", "example-secret")):
        raise RuntimeError("JWT_SECRET_KEY is still a placeholder. Set a unique random production secret.")
    return value
