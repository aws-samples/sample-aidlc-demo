"""Base provider interface — all tool providers implement this."""
from __future__ import annotations
from abc import ABC, abstractmethod
import os


class BaseProvider(ABC):
    """Base class for MCP tool providers.

    Subclass this to add new integrations (Azure DevOps, GitHub, etc.)
    without changing the MCP server or agent code.
    """

    def __init__(self):
        self.base_url = os.getenv(f"{self.provider_name.upper()}_URL", "")
        self.api_token = os.getenv(f"{self.provider_name.upper()}_TOKEN", "")
        self.demo_mode = not bool(self.api_token)

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...
