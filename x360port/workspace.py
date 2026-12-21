"""Layout of a port's work folder and of the repository."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SLOT_NAME = re.compile(r"^[a-z][a-z0-9_]{1,40}$")


def check_slot_name(name: str) -> str:
    if not SLOT_NAME.match(name):
        raise ValueError(
            f"invalid slot name {name!r}: lowercase letters, digits and '_', starting with a letter"
        )
    return name


@dataclass
class Workspace:
    """Everything one port writes, under ``root`` (never inside the repo)."""

    root: Path
    slot: str
    label: str
    source: Path | None = None

    @property
    def disc(self) -> Path:
        return self.root / "disc"

    @property
    def logs(self) -> Path:
        return self.root / "logs"

    @property
    def project(self) -> Path:
        """ReXGlue project folder (manifest, generated C++, build trees)."""
        return self.root / "project"

    @property
    def state_file(self) -> Path:
        return self.root / "state.json"

    @property
    def report_json(self) -> Path:
        return self.root / "report.json"

    @property
    def report_md(self) -> Path:
        return self.root / "report.md"

    @property
    def slot_dir(self) -> Path:
        return REPO_ROOT / "games" / self.slot

    @property
    def package_name(self) -> str:
        return f"com.androidx360.{self.slot}"

    def ensure(self) -> None:
        for path in (self.root, self.disc, self.logs, self.project):
            path.mkdir(parents=True, exist_ok=True)

    # Small key/value store shared by stages (e.g. path of default.xex, title id).
    def load_state(self) -> dict:
        if self.state_file.exists():
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        return {}

    def save_state(self, state: dict) -> None:
        self.state_file.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def tool(name: str, env: str) -> str:
    """Path of an external tool: the env var wins, then PATH."""
    return os.environ.get(env, name)
