"""Runs the stages in order and writes report.json / report.md."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

from x360port.issues import Issue, IssueState
from x360port.stages import STAGE_NAMES, STAGES, Options, StageResult, Status
from x360port.workspace import Workspace


@dataclass
class Report:
    slot: str
    stages: dict[str, StageResult] = field(default_factory=dict)

    @property
    def issues(self) -> list[Issue]:
        found = [i for r in self.stages.values() for i in r.issues]
        return sorted(found, key=lambda i: (i.severity.rank, STAGE_NAMES.index(i.stage)))

    @property
    def open_issues(self) -> list[Issue]:
        return [i for i in self.issues if i.state == IssueState.OPEN]

    def to_json(self) -> dict:
        return {
            "slot": self.slot,
            "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "stages": {n: {"status": r.status.value, "notes": r.notes} for n, r in self.stages.items()},
            "issues": [i.to_json() for i in self.issues],
        }

    def to_markdown(self) -> str:
        lines = [f"# Informe del port: {self.slot}", ""]
        open_issues = self.open_issues
        lines += ["## Qué hacer ahora", ""]
        if not open_issues:
            lines.append("Nada bloquea: todas las etapas que corrieron están bien.")
        for issue in open_issues[:15]:
            where = f" en `0x{issue.address:08X}`" if issue.address is not None else ""
            lines.append(f"- **[{issue.severity.value}]** `{issue.kind}`{where}: {issue.summary} (id `{issue.id}`)")
        if len(open_issues) > 15:
            lines.append(f"- … y {len(open_issues) - 15} más en `report.json`")
        lines += ["", "## Etapas", "", "| Etapa | Estado | Notas |", "| --- | --- | --- |"]
        for name, result in self.stages.items():
            lines.append(f"| `{name}` | {result.status.value} | {'; '.join(result.notes)} |")
        return "\n".join(lines) + "\n"


def run(ws: Workspace, opts: Options, start: str | None = None, stop: str | None = None,
        keep_going: bool = False, echo=print) -> Report:
    ws.ensure()
    first = STAGE_NAMES.index(start) if start else 0
    last = STAGE_NAMES.index(stop) if stop else len(STAGES) - 1
    report = Report(ws.slot)
    for stage in STAGES[first:last + 1]:
        echo(f"[{stage.name}] {stage.title}…")
        try:
            result = stage.run(ws, opts)
        except Exception as err:  # a stage bug must not lose the report
            result = StageResult(Status.FAILED, notes=[f"{type(err).__name__}: {err}"])
        report.stages[stage.name] = result
        echo(f"[{stage.name}] {result.status.value}" + (f": {'; '.join(result.notes)}" if result.notes else ""))
        if result.status in (Status.FAILED, Status.NEEDS_WORK) and not keep_going:
            break
    ws.report_json.write_text(json.dumps(report.to_json(), indent=2), encoding="utf-8")
    ws.report_md.write_text(report.to_markdown(), encoding="utf-8")
    return report
