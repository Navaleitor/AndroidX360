"""Stage 2: read the XEX header and record the game's identity."""

from __future__ import annotations

import json
from pathlib import Path

from x360port.formats import xex
from x360port.issues import Issue, Severity
from x360port.stages.base import Options, Stage, StageResult, Status
from x360port.workspace import Workspace


class Inspect(Stage):
    name = "inspect"
    title = "Leer el XEX"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        state = ws.load_state()
        path = Path(state.get("xex", ws.disc / "default.xex"))
        try:
            info = xex.parse_file(path)
        except (OSError, xex.XexError) as err:
            return StageResult(Status.FAILED, notes=[str(err)])

        data = info.to_json()
        (ws.root / "xex.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        state.update(title_id=data["title_id"], image_base=data["image_base"], entry_point=data["entry_point"])
        ws.save_state(state)

        issues = []
        if info.title_id is None:
            issues.append(Issue("inspect.no_execution_info", self.name, Severity.INFO,
                                "XEX has no execution info: title id unknown"))
        if info.disc_count and info.disc_count > 1:
            issues.append(Issue("inspect.multi_disc", self.name, Severity.INFO,
                                f"game has {info.disc_count} discs; only disc {info.disc_number} was given"))
        notes = [f"title {data['title_id']} v{data['version']}, imports: {', '.join(info.import_libraries) or '-'}"]
        return StageResult(Status.OK, issues=issues, notes=notes)
