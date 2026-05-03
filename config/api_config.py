import json
from dataclasses import dataclass, asdict
from typing import Dict, Optional


@dataclass
class APIConfig:
    host: str
    endpoint: str
    timeout: int = 30
    auth_type: str = "token"
    token: Optional[str] = None
    headers: Dict[str, str] = None

    def __post_init__(self):
        if self.headers is None:
            self.headers = {}
        if self.token and "Authorization" not in self.headers:
            self.headers["Authorization"] = f"Bearer {self.token}"

    @property
    def full_url(self) -> str:
        host = self.host.rstrip("/")
        endpoint = self.endpoint.lstrip("/")
        return f"{host}/{endpoint}"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "APIConfig":
        return cls(
            host=data.get("host", ""),
            endpoint=data.get("endpoint", "/api/report"),
            timeout=data.get("timeout", 30),
            auth_type=data.get("auth_type", "token"),
            token=data.get("token"),
            headers=data.get("headers", {}),
        )

    @classmethod
    def load_from_file(cls, file_path: str) -> "APIConfig":
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)

    def save_to_file(self, file_path: str) -> None:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)
