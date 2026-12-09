"""Pluggable publishers for WhatsApp Channel delivery or dry-run export."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
import httpx


class DryRunPublisher:
    """Prints messages to stdout without sending externally."""

    def send(self, message: str) -> bool:
        print("=" * 60)
        print(message)
        print("=" * 60)
        return True


class FileExportPublisher:
    """Appends formatted WhatsApp messages to a dated text file for manual forwarding."""

    def __init__(self, output_dir: str | Path = "output") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def send(self, message: str) -> bool:
        filename = f"whatsapp_posts_{datetime.now().strftime('%Y-%m-%d')}.txt"
        target = self.output_dir / filename
        with target.open("a", encoding="utf-8") as fh:
            fh.write(message + "\n\n" + ("-" * 50) + "\n\n")
        return True


class WhapiChannelPublisher:
    """Publishes text posts directly to a WhatsApp Channel via Whapi.Cloud REST API."""

    def __init__(
        self,
        token: str | None = None,
        channel_id: str | None = None,
        base_url: str = "https://gate.whapi.cloud",
    ) -> None:
        self.token = token or os.getenv("WHAPI_TOKEN", "")
        self.channel_id = channel_id or os.getenv("WHAPI_CHANNEL_ID", "")
        self.base_url = base_url.rstrip("/")
        if not self.token or not self.channel_id:
            raise ValueError(
                "WHAPI_TOKEN and WHAPI_CHANNEL_ID must be set to publish via Whapi.Cloud."
            )

    def send(self, message: str) -> bool:
        url = f"{self.base_url}/messages/text"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }
        payload = {
            "to": self.channel_id,
            "body": message,
        }
        response = httpx.post(url, json=payload, headers=headers, timeout=30.0)
        response.raise_for_status()
        return True
