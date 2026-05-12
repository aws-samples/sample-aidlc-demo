"""SonarQube provider — code quality scanning."""
from __future__ import annotations
from .base_provider import BaseProvider


class SonarQubeProvider(BaseProvider):
    provider_name = "sonarqube"

    def __init__(self):
        super().__init__()
        self._scans: dict[str, dict] = {}

    async def scan(
        self, project_key: str, code_files: list[dict] = None,
    ) -> dict:
        # Demo: simulate a scan result
        result = {
            "project_key": project_key,
            "status": "completed",
            "quality_gate": "PASSED",
            "metrics": {
                "bugs": 0,
                "vulnerabilities": 0,
                "code_smells": 2,
                "coverage": 85.5,
                "duplications": 1.2,
            },
        }
        self._scans[project_key] = result
        return result

    async def get_results(self, project_key: str) -> dict:
        return self._scans.get(project_key, {
            "error": f"No scan found for {project_key}"
        })
