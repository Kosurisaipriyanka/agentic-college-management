"""Validation helpers for deployment-facing configuration."""

from urllib.parse import urlsplit


def parse_cors_origins(raw: str | None) -> list[str]:
    origins = []
    for item in (raw or "").split(","):
        origin = item.strip().rstrip("/")
        if not origin:
            continue
        if origin == "*":
            raise RuntimeError("CORS_ALLOWED_ORIGINS cannot contain '*'. Specify exact trusted origins.")
        parsed = urlsplit(origin)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.path
            or parsed.query
            or parsed.fragment
            or parsed.username
            or parsed.password
        ):
            raise RuntimeError(f"Invalid CORS origin: {origin}")
        if origin not in origins:
            origins.append(origin)
    return origins
