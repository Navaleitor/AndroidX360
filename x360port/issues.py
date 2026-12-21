"""Issues: the contract between the deterministic pipeline and the agents."""

from __future__ import annotations

import enum
import hashlib
from dataclasses import asdict, dataclass, field


class Severity(str, enum.Enum):
    """How much an issue blocks the port, highest first."""

    BLOCKS_BUILD = "blocks_build"
    BLOCKS_BOOT = "blocks_boot"
    VISUAL = "visual"
    PERFORMANCE = "performance"
    INFO = "info"

    @property
    def rank(self) -> int:
        return list(Severity).index(self)


class IssueState(str, enum.Enum):
    OPEN = "open"
    FIXED = "fixed"
    BLOCKED = "blocked"  # an agent could not fix it: needs a person


@dataclass
class Issue:
    kind: str  # e.g. "codegen.branch_unresolved"; picks the agent role
    stage: str
    severity: Severity
    summary: str
    evidence: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    address: int | None = None
    state: IssueState = IssueState.OPEN

    @property
    def id(self) -> str:
        """Stable id, so the same problem keeps its id across runs."""
        key = f"{self.kind}|{self.stage}|{self.address}|{self.summary}"
        return hashlib.sha1(key.encode()).hexdigest()[:10]

    def to_json(self) -> dict:
        data = asdict(self)
        data["id"] = self.id
        data["severity"] = self.severity.value
        data["state"] = self.state.value
        if self.address is not None:
            data["address"] = f"0x{self.address:08X}"
        return data

    @classmethod
    def from_json(cls, data: dict) -> "Issue":
        address = data.get("address")
        return cls(
            kind=data["kind"],
            stage=data["stage"],
            severity=Severity(data["severity"]),
            summary=data["summary"],
            evidence=list(data.get("evidence", [])),
            files=list(data.get("files", [])),
            address=int(address, 16) if isinstance(address, str) else address,
            state=IssueState(data.get("state", "open")),
        )
