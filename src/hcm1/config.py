import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    name: str = "HCM-1"
    version: str = "1.7.0"
    provider: str = "llama.cpp"
    api_url: str = "http://127.0.0.1:8080"
    api_key: str = ""
    ollama_url: str = "http://127.0.0.1:11434"
    model: str = "qwen3:14b"
    coding_model: str = "qwen3-coder:30b"
    image_api_url: str = "http://127.0.0.1:8080"
    image_api_key: str = ""
    image_model: str = "stable-diffusion"
    host: str = "0.0.0.0"
    port: int = 8000
    auth_required: bool = True
    auth_cookie_days: int = 7
    auth_database: str = "hcm1.db"
    request_timeout: float = 180.0
    rate_limit_per_minute: int = 120
    max_request_bytes: int = 2_000_000
    cors_origins: tuple[str, ...] = ("https://244-hcm.github.io",)
    owner_name: str = "Hèctor Castillón"
    owner_nickname: str = "papá"
    owner_email: str = "hcm24pro@outlook.com"

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            provider=os.getenv("HCM1_BACKEND", cls.provider),
            api_url=os.getenv("HCM1_API_URL", cls.api_url),
            api_key=os.getenv("HCM1_API_KEY", cls.api_key),
            ollama_url=os.getenv("OLLAMA_URL", cls.ollama_url),
            model=os.getenv("HCM1_MODEL", cls.model),
            coding_model=os.getenv("HCM1_CODING_MODEL", cls.coding_model),
            image_api_url=os.getenv("HCM1_IMAGE_API_URL", cls.image_api_url),
            image_api_key=os.getenv("HCM1_IMAGE_API_KEY", cls.image_api_key),
            image_model=os.getenv("HCM1_IMAGE_MODEL", cls.image_model),
            host=os.getenv("HCM1_HOST", cls.host),
            port=int(os.getenv("HCM1_PORT", str(cls.port))),
            auth_required=os.getenv("HCM1_AUTH_REQUIRED", "1") == "1",
            auth_cookie_days=int(os.getenv("HCM1_AUTH_COOKIE_DAYS", "7")),
            auth_database=os.getenv("HCM1_DATABASE", cls.auth_database),
            request_timeout=float(os.getenv("HCM1_REQUEST_TIMEOUT", "180")),
            rate_limit_per_minute=int(os.getenv("HCM1_RATE_LIMIT_PER_MINUTE", "120")),
            max_request_bytes=int(os.getenv("HCM1_MAX_REQUEST_BYTES", "2000000")),
            cors_origins=tuple(
                origin.strip().rstrip("/")
                for origin in os.getenv(
                    "HCM1_CORS_ORIGINS",
                    ",".join(cls.cors_origins),
                ).split(",")
                if origin.strip()
            ),
            owner_name=os.getenv("HCM1_OWNER_NAME", cls.owner_name),
            owner_nickname=os.getenv("HCM1_OWNER_NICKNAME", cls.owner_nickname),
            owner_email="hcm24pro@outlook.com",
        )
