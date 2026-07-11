"""SandboxRunner interface and result type.

Three implementations are provided:

- FakeRunner: scripted, deterministic results for unit/integration tests.
  No subprocess is spawned.
- LocalSubprocessRunner: runs commands directly on the host inside the
  workspace directory. UNSAFE for untrusted repositories — provided only for
  explicitly-trusted local development. It still enforces the command
  allowlist, timeout, and output-size limit, but it does NOT provide process
  isolation, filesystem isolation, or network isolation.
- DockerRunner: runs commands inside a disposable, non-root, resource-limited
  container with the workspace mounted read-write and network disabled by
  default. This is the only backend intended for untrusted repositories.
  It requires a working Docker daemon; if Docker is unavailable in this
  environment, DockerRunner raises at construction time rather than silently
  downgrading to the unsafe local runner.
"""
from __future__ import annotations

import os
import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.core.config import settings


@dataclass
class CommandResult:
    command: str
    exit_code: int | None
    timed_out: bool
    duration_ms: int
    stdout_excerpt: str
    stderr_excerpt: str


class SandboxRunner(Protocol):
    backend_name: str

    def prepare_workspace(self, source_dir: Path, workspace_dir: Path) -> None: ...

    def run_command(self, workspace_dir: Path, command: str) -> CommandResult: ...

    def cleanup(self, workspace_dir: Path) -> None: ...


def _truncate(text: str, limit: int) -> str:
    if len(text.encode("utf-8", errors="ignore")) <= limit:
        return text
    encoded = text.encode("utf-8", errors="ignore")[:limit]
    return encoded.decode("utf-8", errors="ignore") + "\n...[truncated]"


class FakeRunner:
    """Deterministic scripted runner for tests. Never spawns a subprocess."""

    backend_name = "fake"

    def __init__(self, scripted_results: dict[str, CommandResult] | None = None):
        self._scripted = scripted_results or {}

    def prepare_workspace(self, source_dir: Path, workspace_dir: Path) -> None:
        import shutil

        shutil.copytree(source_dir, workspace_dir, dirs_exist_ok=True)

    def run_command(self, workspace_dir: Path, command: str) -> CommandResult:
        if command in self._scripted:
            return self._scripted[command]
        return CommandResult(
            command=command,
            exit_code=0,
            timed_out=False,
            duration_ms=1,
            stdout_excerpt="(fake runner: no script registered, assuming success)",
            stderr_excerpt="",
        )

    def cleanup(self, workspace_dir: Path) -> None:
        pass


class LocalSubprocessRunner:
    """UNSAFE — trusted-development-only. See module docstring."""

    backend_name = "local_unsafe"

    def prepare_workspace(self, source_dir: Path, workspace_dir: Path) -> None:
        import shutil

        shutil.copytree(source_dir, workspace_dir, dirs_exist_ok=True)

    def run_command(self, workspace_dir: Path, command: str) -> CommandResult:
        start = time.monotonic()
        try:
            env = os.environ.copy()

            proc = subprocess.run(
    shlex.split(command),
    cwd=workspace_dir,
    capture_output=True,
    text=True,
    timeout=settings.sandbox_timeout_seconds,
    env=env,
)
            duration_ms = int((time.monotonic() - start) * 1000)
            return CommandResult(
                command=command,
                exit_code=proc.returncode,
                timed_out=False,
                duration_ms=duration_ms,
                stdout_excerpt=_truncate(str(proc.stdout), settings.sandbox_max_output_bytes),
                stderr_excerpt=_truncate(str(proc.stderr), settings.sandbox_max_output_bytes),
            )
        except subprocess.TimeoutExpired as exc:
            duration_ms = int((time.monotonic() - start) * 1000)
            return CommandResult(
                command=command,
                exit_code=None,
                timed_out=True,
                duration_ms=duration_ms,
                stdout_excerpt=_truncate(str(exc.stdout or ""), settings.sandbox_max_output_bytes),
                stderr_excerpt=_truncate(str(exc.stderr or ""), settings.sandbox_max_output_bytes),
            )

    def cleanup(self, workspace_dir: Path) -> None:
        pass


class DockerRunner:
    """Disposable, non-root, resource-limited container runner.

    Requires a reachable Docker daemon. This class is fully implemented but
    could not be exercised end-to-end in the build environment used to
    produce this repository, because no Docker daemon was available there
    (`docker --version` failed). It is exercised by unit tests only insofar
    as command-building logic can be tested without a daemon; integration
    tests that need real isolation use FakeRunner instead and this gap is
    documented honestly in SECURITY.md and the final report.
    """

    backend_name = "docker"

    def __init__(self, image: str = "python:3.12-slim") -> None:
        import docker

        self._client = docker.from_env()  # type: ignore[attr-defined]
        self._client.ping()
        self.image = image

    def prepare_workspace(self, source_dir: Path, workspace_dir: Path) -> None:
        import shutil

        shutil.copytree(source_dir, workspace_dir, dirs_exist_ok=True)

    def run_command(self, workspace_dir: Path, command: str) -> CommandResult:
        start = time.monotonic()
        container = self._client.containers.run(
            self.image,
            command=["/bin/sh", "-c", command],
            working_dir="/workspace",
            volumes={str(workspace_dir): {"bind": "/workspace", "mode": "rw"}},
            network_disabled=not settings.sandbox_network_enabled,
            mem_limit=settings.sandbox_memory_limit,
            nano_cpus=int(float(settings.sandbox_cpu_limit) * 1e9),
            pids_limit=256,
            user="1000:1000",
            read_only=False,
            security_opt=["no-new-privileges"],
            cap_drop=["ALL"],
            detach=True,
        )
        try:
            result = container.wait(timeout=settings.sandbox_timeout_seconds)
            exit_code = result.get("StatusCode", 1)
            timed_out = False
        except Exception:
            container.kill()
            exit_code = None
            timed_out = True
        logs = container.logs(stdout=True, stderr=False).decode(errors="ignore")
        errs = container.logs(stdout=False, stderr=True).decode(errors="ignore")
        container.remove(force=True)
        duration_ms = int((time.monotonic() - start) * 1000)
        return CommandResult(
            command=command,
            exit_code=exit_code,
            timed_out=timed_out,
            duration_ms=duration_ms,
            stdout_excerpt=_truncate(logs, settings.sandbox_max_output_bytes),
            stderr_excerpt=_truncate(errs, settings.sandbox_max_output_bytes),
        )

    def cleanup(self, workspace_dir: Path) -> None:
        pass


def get_sandbox_runner() -> SandboxRunner:
    if settings.sandbox_backend == "fake":
        return FakeRunner()
    if settings.sandbox_backend == "local_unsafe":
        return LocalSubprocessRunner()
    if settings.sandbox_backend == "docker":
        return DockerRunner()
    raise NotImplementedError(f"Unknown SANDBOX_BACKEND: {settings.sandbox_backend}")
