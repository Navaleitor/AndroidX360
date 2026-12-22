"""Stage 4: create ``games/<slot>/`` from ``games/_template`` (never overwrites)."""

from __future__ import annotations

import shutil

from x360port.stages.base import Options, Stage, StageResult, Status
from x360port.workspace import REPO_ROOT, Workspace

TEMPLATE = REPO_ROOT / "games" / "_template"


class Slot(Stage):
    name = "slot"
    title = "Crear la ranura del juego"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        state = ws.load_state()
        values = {
            "SLOT": ws.slot,
            "LABEL": ws.label,
            "PACKAGE": ws.package_name,
            "TITLE_ID": state.get("title_id") or "00000000",
            "XEX": state.get("xex_name", "default.xex"),
        }
        written = []
        for src in TEMPLATE.rglob("*"):
            dst = ws.slot_dir / src.relative_to(TEMPLATE)
            if src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
                continue
            if dst.exists():
                continue  # hand/agent work lives here: keep it
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                text = src.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                shutil.copy2(src, dst)
            else:
                for key, value in values.items():
                    text = text.replace("{{" + key + "}}", value)
                dst.write_text(text, encoding="utf-8")
            written.append(str(dst.relative_to(REPO_ROOT)))
        return StageResult(Status.OK, notes=[f"{len(written)} files written" if written else "slot already exists"])
