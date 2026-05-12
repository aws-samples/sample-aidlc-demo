"""Bitbucket provider — manages code repositories."""
from __future__ import annotations
from .base_provider import BaseProvider


class BitbucketProvider(BaseProvider):
    provider_name = "bitbucket"

    def __init__(self):
        super().__init__()
        self._branches: dict[str, list] = {}
        self._files: dict[str, dict] = {}
        self._prs: list[dict] = []

    async def create_branch(
        self, repo: str, branch_name: str, from_branch: str = "main",
    ) -> dict:
        key = f"{repo}/{branch_name}"
        self._branches.setdefault(repo, []).append(branch_name)
        return {
            "repo": repo,
            "branch": branch_name,
            "from": from_branch,
            "status": "created",
        }

    async def push_code(
        self, repo: str, branch: str, files: list[dict],
        commit_message: str,
    ) -> dict:
        key = f"{repo}/{branch}"
        self._files[key] = files
        return {
            "repo": repo,
            "branch": branch,
            "files_pushed": len(files),
            "commit_message": commit_message,
            "status": "pushed",
        }

    async def create_pr(
        self, repo: str, title: str, source_branch: str,
        target_branch: str = "main", description: str = "",
    ) -> dict:
        pr = {
            "id": len(self._prs) + 1,
            "repo": repo,
            "title": title,
            "source": source_branch,
            "target": target_branch,
            "description": description,
            "status": "open",
        }
        self._prs.append(pr)
        return pr
