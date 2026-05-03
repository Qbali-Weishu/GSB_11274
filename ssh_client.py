import paramiko
from typing import Optional
from config.settings import ServerConfig


class SSHClient:
    def __init__(self, server_config: ServerConfig):
        self.config = server_config
        self.client: Optional[paramiko.SSHClient] = None

    def connect(self) -> None:
        if self.client is not None and self.client.get_transport() is not None:
            if self.client.get_transport().is_active():
                return

        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        connect_kwargs = {
            "hostname": self.config.host,
            "port": self.config.port,
            "username": self.config.username,
            "timeout": 10,
        }

        if self.config.password:
            connect_kwargs["password"] = self.config.password
        if self.config.key_file:
            connect_kwargs["key_filename"] = self.config.key_file

        self.client.connect(**connect_kwargs)

    def disconnect(self) -> None:
        if self.client:
            self.client.close()
            self.client = None

    def execute_command(self, command: str) -> str:
        if self.client is None:
            self.connect()

        stdin, stdout, stderr = self.client.exec_command(command)
        output = stdout.read().decode("utf-8")
        error = stderr.read().decode("utf-8")

        if error and not output:
            raise RuntimeError(f"Command failed: {error}")

        return output

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()
