"""Fix loop: run the pipeline, hand each open issue to its agent, repeat.

Agents run as Claude Code in headless mode (``claude -p``), one process per
issue, with the role prompt, the issue and the paths it may write. Set
``X360_AGENT_CMD`` to use another command; it gets the task on stdin.
Without ``--execute`` the runner only writes the task files, so a person (or
any other agent) can work through them.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
from pathlib import Path

from x360port import pipeline
from x360port.agents.roles import Role, role_for
from x360port.issues import Issue
from x360port.stages import STAGE_NAMES, Options
from x360port.workspace import REPO_ROOT, Workspace

PROMPTS = Path(__file__).parent / "prompts"
DEFAULT_MODEL = "claude-opus-5-5"


def build_task(ws: Workspace, issue: Issue, role: Role) -> str:
    common = (PROMPTS / "common.md").read_text(encoding="utf-8")
    specific = (PROMPTS / role.prompt).read_text(encoding="utf-8")
    writable = "\n".join(f"- {p.format(slot=ws.slot)}" for p in role.writable)
    return f"""{common}

{specific}

## Tu tarea

Ranura: `{ws.slot}` ({ws.label}). Carpeta de trabajo: `{ws.root}`.
Informe completo: `{ws.report_md}` y `{ws.report_json}`. Logs: `{ws.logs}`.

Incidencia `{issue.id}`:

```json
{json.dumps(issue.to_json(), indent=2, ensure_ascii=False)}
```

Solo puedes modificar:
{writable}

Cuando acabes, vuelve a lanzar la etapa con:

    python -m x360port port --work {ws.root} --slot {ws.slot} --from {role.rerun_from}

y termina con una línea `RESULT: fixed`, `RESULT: blocked <motivo>` o `RESULT: retry <qué falta>`.
"""


def agent_command(role: Role, ws: Workspace) -> list[str]:
    if custom := os.environ.get("X360_AGENT_CMD"):
        return shlex.split(custom)
    model = os.environ.get("X360_AGENT_MODEL", DEFAULT_MODEL)
    allowed = ["Read", "Grep", "Glob", "Edit", "Write", "Bash(python -m x360port:*)"]
    return ["claude", "-p", "--model", model, "--output-format", "json",
            "--allowedTools", ",".join(allowed), "--add-dir", str(ws.root)]


def write_tasks(ws: Workspace, issues: list[Issue]) -> list[Path]:
    folder = ws.root / "agent-tasks"
    folder.mkdir(exist_ok=True)
    paths = []
    for issue in issues:
        role = role_for(issue.kind)
        path = folder / f"{issue.severity.rank}-{role.name}-{issue.id}.md"
        path.write_text(build_task(ws, issue, role), encoding="utf-8")
        paths.append(path)
    return paths


def run_agent(ws: Workspace, issue: Issue) -> str:
    role = role_for(issue.kind)
    task = build_task(ws, issue, role)
    proc = subprocess.run(agent_command(role, ws), input=task, cwd=REPO_ROOT,
                          capture_output=True, text=True, errors="replace")
    log = ws.logs / f"agent-{role.name}-{issue.id}.log"
    log.write_text(proc.stdout + proc.stderr, encoding="utf-8")
    for line in reversed(proc.stdout.splitlines()):
        if "RESULT:" in line:
            return line.split("RESULT:", 1)[1].strip().split('"')[0]
    return "retry no RESULT line"


def fix_loop(ws: Workspace, opts: Options, execute: bool, max_rounds: int = 10,
             max_per_round: int = 3, echo=print) -> pipeline.Report:
    start = None
    blocked: set[str] = set()
    for round_no in range(1, max_rounds + 1):
        report = pipeline.run(ws, opts, start=start, echo=echo)
        todo = [i for i in report.open_issues if i.id not in blocked]
        if not todo:
            echo("no open issues left")
            return report
        paths = write_tasks(ws, todo)
        echo(f"round {round_no}: {len(todo)} open issues, tasks in {paths[0].parent}")
        if not execute:
            return report
        reruns = []
        for issue in todo[:max_per_round]:
            role = role_for(issue.kind)
            outcome = run_agent(ws, issue)
            echo(f"  {role.name} on {issue.id}: {outcome}")
            if outcome.startswith("blocked"):
                blocked.add(issue.id)
            reruns.append(role.rerun_from)
        start = min(reruns, key=STAGE_NAMES.index) if reruns else None
    echo("stopped: round limit reached")
    return report
