"""Lifecycle: environments, previews, promotion, code, API versions, backups and snapshots."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ._base import Service, seg


class Environments(Service):
    """The project's environments (``development``, ``production``, previews…). These calls are not scoped to the client's environment."""

    def _project(self, suffix: str = "") -> str:
        return "/platform/v1/envs" + suffix

    def list(self) -> Any:
        return self._c._call("GET", self._project(), retry=True)

    def create(self, name: str, *, copy_from: str | None = None) -> Any:
        """A new environment, optionally with another's definitions copied in."""
        return self._c._call("POST", self._project(), json={"name": name, **({"copy_from": copy_from} if copy_from else {})})

    def get_one(self, name: str | None = None) -> Any:
        return self._c._call("GET", self._project(seg(name or self.env)), retry=True)

    def update(self, name: str, *, infra: Mapping[str, Any] | None = None, auth: Mapping[str, Any] | None = None, settings: Mapping[str, Any] | None = None, is_default: bool | None = None) -> Any:
        """Change an environment's infrastructure, sign-in settings or settings; each is merged in."""
        body = {k: v for k, v in {"infra": infra, "auth": auth, "settings": settings, "is_default": is_default}.items() if v is not None}
        return self._c._call("PATCH", self._project(seg(name)), json=body)

    def delete_environment(self, name: str) -> Any:
        return self._c._call("DELETE", self._project(seg(name)))

    def create_preview(
        self, ref: str, *, name: str | None = None, expires_in_hours: int = 72, infra: Mapping[str, Any] | None = None,
        auth: Mapping[str, Any] | None = None, settings: Mapping[str, Any] | None = None,
    ) -> Any:
        """A short-lived copy for a branch or pull request (``ref``: lowercase letters, digits and hyphens); it expires by itself."""
        body: dict[str, Any] = {"ref": ref, "expires_in_hours": expires_in_hours, "infra": dict(infra or {}), "auth": dict(auth or {})}
        if name:
            body["name"] = name
        if settings is not None:
            body["settings"] = dict(settings)
        return self.post("/previews", body)

    def delete_preview(self, preview: str) -> Any:
        return self.delete(seg("previews", preview))

    def promote(self, to: str, *, include: Sequence[str] | None = None, dry_run: bool = False) -> Any:
        """Copy this environment's definitions (never secrets or keys) to *to*. ``include`` limits the kinds; ``dry_run`` only reports what would change."""
        return self.post("/promote", {"to": to, "dry_run": dry_run, **({"include": list(include)} if include is not None else {})})

    def code(self, *, data: bool = False) -> Any:
        """This environment written as ``.pwa`` files: ``{"files": {name: text}, "revision": …}``. ``data`` adds sample rows."""
        return self.get("/code" + ("?data=true" if data else ""))

    def plan_code(self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None) -> Any:
        """What deploying *files* to this environment would change, and the problems in them."""
        return self.post("/code/plan", {"files": dict(files), "variables": dict(variables or {})})

    def deploy_code(
        self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None, revision: str | None = None, allow_destructive: bool = False
    ) -> Any:
        """Make this environment match *files*."""
        body = {"files": dict(files), "variables": dict(variables or {}), "revision": revision, "allow_destructive": allow_destructive}
        return self.post("/code/deploy", body)

    def install_app(self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None) -> Any:
        """Build an app written in ``.pwa`` into this environment, which must still be empty."""
        return self.post("/code/install", {"files": dict(files), "variables": dict(variables or {})})

    def check_app(self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None) -> Any:
        """What an app declares and the variables it needs. Not scoped to an environment."""
        return self._c._call("POST", "/platform/v1/code/check", json={"files": dict(files), "variables": dict(variables or {})})

    def create_from_app(
        self, files: Mapping[str, str], *, variables: Mapping[str, str] | None = None, environments: Sequence[str] | None = None
    ) -> Any:
        """Build new environments from an app; each must not exist yet. Not scoped to an environment."""
        body = {"files": dict(files), "variables": dict(variables or {}), "environments": list(environments) if environments else None}
        return self._c._call("POST", "/platform/v1/code/install", json=body)

    def reload_code(self) -> Any:
        """Re-read the deployed function code now."""
        return self._c._call("POST", "/platform/v1/code/reload")


class Versions(Service):
    """API versions served side by side. ``v1`` is always the live API; another environment's definitions released as ``v2`` are served at
    ``/rest/v2`` over this environment's tables, until you retire them."""

    def list(self) -> Any:
        """The live API first, then every released version."""
        return self.get("/versions")

    def check(self, from_env: str) -> Any:
        """Whether *from_env*'s definitions can be served here as a version, and what would be added or left out."""
        return self.post("/versions/check", {"from_env": from_env})

    def release(self, name: str, from_env: str, *, notes: str = "") -> Any:
        """Serve *from_env*'s definitions as ``/rest/<name>`` (``v2``, ``v3``…). A name is never reused."""
        return self.post("/versions", {"name": name, "from_env": from_env, "notes": notes})

    def retire(self, name: str) -> Any:
        """Stop serving a version."""
        return self.post(seg("versions", name, "retire"))


class Backups(Service):
    """Whole-environment backups you download, stored snapshots, and restores."""

    def download(self, *, include: Sequence[str] | None = None, data: bool = False, max_rows: int | None = None) -> Any:
        """A backup document: ``definitions``, ``settings``, ``users`` and, with ``data=True``, rows (up to ``max_rows`` per table)."""
        return self.get("/backup", include=",".join(include) if include else None, data="true" if data else None, max_rows=max_rows)

    def restore(
        self, backup: Mapping[str, Any], *, include: Sequence[str] | None = None, strategy: str = "merge", dry_run: bool = False, confirm: str | None = None,
        safety_snapshot: bool | None = None,
    ) -> Any:
        """Put a downloaded backup back. ``strategy="replace"`` first removes what the chosen parts hold and needs ``confirm`` = the environment's name.

        A ``replace`` saves the environment as it is first (a "Before a restore" snapshot, its id in the answer's ``safety_snapshot``); pass
        ``safety_snapshot`` to choose. A dry run also returns ``current``: what the environment holds now."""
        body: dict[str, Any] = {"backup": dict(backup), "strategy": strategy, "dry_run": dry_run}
        if safety_snapshot is not None:
            body["safety_snapshot"] = safety_snapshot
        if include is not None:
            body["include"] = list(include)
        if confirm:
            body["confirm"] = confirm
        return self.post("/restore", body)

    def set_schedule(
        self, *, enabled: bool = True, frequency: str = "daily", hour: int = 3, weekday: int = 0, keep_last: int = 7, keep_days: int = 30, include: Sequence[str] = (),
    ) -> Any:
        """Automatic snapshots: ``frequency`` hourly, daily (at ``hour`` UTC) or weekly (on ``weekday``, 0 = Monday); older ones are pruned past ``keep_last`` and ``keep_days``."""
        return self.put("/backup-schedule", {"enabled": enabled, "frequency": frequency, "hour": hour, "weekday": weekday, "keep_last": keep_last, "keep_days": keep_days, "include": list(include)})

    # snapshots
    def snapshots(self) -> Any:
        return self.get("/snapshots")

    def snapshot(self, name: str = "", *, note: str = "", include: Sequence[str] | None = None) -> Any:
        """Take a snapshot now and keep it."""
        return self.post("/snapshots", {"name": name, "note": note, **({"include": list(include)} if include is not None else {})})

    def update_snapshot(self, snapshot_id: str, *, name: str | None = None, note: str | None = None, pinned: bool | None = None) -> Any:
        """Rename it, annotate it, or pin it so pruning keeps it."""
        return self.patch(seg("snapshots", snapshot_id), {k: v for k, v in {"name": name, "note": note, "pinned": pinned}.items() if v is not None})

    def remove_snapshot(self, snapshot_id: str) -> Any:
        return self.delete(seg("snapshots", snapshot_id))

    def download_snapshot(self, snapshot_id: str) -> Any:
        return self.get(seg("snapshots", snapshot_id, "download"))

    def verify_snapshot(self, snapshot_id: str) -> Any:
        """Check the stored snapshot is intact."""
        return self.post(seg("snapshots", snapshot_id, "verify"))

    def restore_snapshot(
        self, snapshot_id: str, *, include: Sequence[str] | None = None, strategy: str = "merge", dry_run: bool = False, confirm: str | None = None,
        safety_snapshot: bool = True,
    ) -> Any:
        """Restore a snapshot; a snapshot of the current state is taken first unless ``safety_snapshot=False``."""
        body: dict[str, Any] = {"strategy": strategy, "dry_run": dry_run, "safety_snapshot": safety_snapshot}
        if include is not None:
            body["include"] = list(include)
        if confirm:
            body["confirm"] = confirm
        return self.post(seg("snapshots", snapshot_id, "restore"), body)
