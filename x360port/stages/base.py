"""Stage contract: every pipeline step is a ``Stage`` that returns a ``StageResult``."""

from __future__ import annotations

import enum
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from x360port.issues import Issue
from x360port.workspace import Workspace


TIMED_OUT = 124  # same code as coreutils' timeout


class Status(str, enum.Enum):
    OK = "ok"
    NEEDS_WORK = "needs_work"  # ran, but left issues that block later stages
    FAILED = "failed"  # could not run (missing tool, bad input)
    SKIPPED = "skipped"


@dataclass
class StageResult:
    status: Status
    issues: list[Issue] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class Options:
    seconds: int = 300
    phone: bool = False
    dry_run: bool = False  # print external commands instead of running them


class Stage:
    name: str = ""
    title: str = ""

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        raise NotImplementedError

    # Helpers shared by stages that wrap external tools.
    def log_path(self, ws: Workspace) -> Path:
        return ws.logs / f"{self.name}.log"

    def require_tool(self, exe: str) -> str | None:
        """Returns an error message if ``exe`` is not runnable."""
        if Path(exe).is_file() or shutil.which(exe):
            return None
        return f"tool not found: {exe} (install it or set its environment variable; see docs/GUIA.md)"

    def run_tool(
        self, ws: Workspace, opts: Options, cmd: Sequence[str], cwd: Path | None = None, env: dict | None = None,
        timeout: float | None = None,
    ) -> tuple[int, str]:
        """Runs ``cmd``, appends its output to the stage log, returns (exit code, output).

        With ``timeout``, a program still running after that many seconds is stopped and
        the exit code is ``TIMED_OUT``.
        """
        line = " ".join(str(c) for c in cmd)
        with open(self.log_path(ws), "a", encoding="utf-8") as log:
            log.write(f"$ {line}\n")
            if opts.dry_run:
                log.write("(dry run)\n")
                return 0, ""
            proc = subprocess.Popen([str(c) for c in cmd], cwd=cwd, env=env, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            try:
                out, _ = proc.communicate(timeout=timeout)
                code = proc.returncode
            except subprocess.TimeoutExpired:
                proc.kill()
                out, _ = proc.communicate()
                code = TIMED_OUT
            log.write(out)
            log.write(f"[exit {code}]\n")
        return code, out
