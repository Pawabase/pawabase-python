"""Lifecycle: the project's definitions as ``.pwa`` code."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ._base import STUDIO, Service


class Environments(Service):
    prefix = STUDIO
    """The project's definitions as code. An instance is one project, so these calls are not scoped to another environment."""

    def code(self, *, data: bool = False) -> Any:
        """This project written as ``.pwa`` files: ``{"files": {name: text}, "revision": …}``. ``data`` adds sample rows."""
        return self.get("/code", data="true" if data else None)

    def plan_code(self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None) -> Any:
        """What deploying *files* would change, and the problems in them."""
        return self.post("/code/plan", {"files": dict(files), "variables": dict(variables or {})})

    def deploy_code(
        self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None, revision: str | None = None, allow_destructive: bool = False
    ) -> Any:
        """Make this project match *files*."""
        body = {"files": dict(files), "variables": dict(variables or {}), "revision": revision, "allow_destructive": allow_destructive}
        return self.post("/code/deploy", body)

    def install_app(self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None) -> Any:
        """Build an app written in ``.pwa`` into this project, which must still be empty."""
        return self.post("/code/install", {"files": dict(files), "variables": dict(variables or {})})

    def check_app(self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None) -> Any:
        """What an app declares and the variables it needs."""
        return self.post("/code/check", {"files": dict(files), "variables": dict(variables or {})})

    def create_from_app(self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None) -> Any:
        """Build this empty project from an app."""
        return self.install_app(files, variables=variables)

    def reload_code(self) -> Any:
        """Re-read the deployed function code now."""
        return self.post("/code/reload")
