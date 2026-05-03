import json
from typing import Dict, Any, Optional
import requests
from config.api_config import APIConfig


class APIClient:
    def __init__(self, api_config: APIConfig):
        self.config = api_config

    def send_report(self, report_data: Dict[str, Any]) -> Dict[str, Any]:
        headers = self.config.headers.copy()
        headers.setdefault("Content-Type", "application/json")

        response = requests.post(
            self.config.full_url,
            json=report_data,
            headers=headers,
            timeout=self.config.timeout,
        )
        response.raise_for_status()
        return response.json()

    def test_connection(self) -> bool:
        try:
            response = requests.get(
                f"{self.config.host.rstrip('/')}/health",
                headers=self.config.headers,
                timeout=5,
            )
            return response.status_code == 200
        except Exception:
            return False
