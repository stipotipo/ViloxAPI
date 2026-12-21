import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    api_key: str
    upstream_base_url: str
    upstream_api_key: str
    host: str
    port: int
    model_name: str

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            api_key=os.environ.get("VILOXAPI_KEY", ""),
            upstream_base_url=os.environ.get("VILOXAPI_UPSTREAM_URL", "").rstrip("/"),
            upstream_api_key=os.environ.get("VILOXAPI_UPSTREAM_KEY", ""),
            host=os.environ.get("VILOXAPI_HOST", "127.0.0.1"),
            port=int(os.environ.get("VILOXAPI_PORT", "18710")),
            model_name=os.environ.get("VILOXAPI_MODEL", "vilox-spark"),
        )
