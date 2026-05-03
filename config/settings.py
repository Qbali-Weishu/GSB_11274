import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv


@dataclass
class ServerConfig:
    host: str
    username: str
    password: Optional[str] = None
    port: int = 22
    key_file: Optional[str] = None


@dataclass
class Settings:
    server: ServerConfig
    api_config_path: str = "config/api_config.json"

    @classmethod
    def load_from_env(cls, env_file: str = ".env") -> "Settings":
        load_dotenv(env_file)

        server = ServerConfig(
            host=os.getenv("host", ""),
            username=os.getenv("username", ""),
            password=os.getenv("password"),
            port=int(os.getenv("port", 22)),
            key_file=os.getenv("key_file"),
        )

        if not server.host:
            raise ValueError("Server host is required in .env file")
        if not server.username:
            raise ValueError("Server username is required in .env file")

        return cls(
            server=server,
            api_config_path=os.getenv("API_CONFIG_PATH", "config/api_config.json"),
        )
