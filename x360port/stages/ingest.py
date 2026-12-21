"""Stage 1: get the game files into ``<work>/disc``."""

from __future__ import annotations

import shutil
from pathlib import Path

from x360port.formats import xdvdfs
from x360port.issues import Issue, Severity
from x360port.stages.base import Options, Stage, StageResult, Status
from x360port.workspace import Workspace, tool


def find_default_xex(root: Path) -> Path | None:
    for name in ("default.xex", "Default.xex", "DEFAULT.XEX"):
        if (root / name).is_file():
            return root / name
    found = sorted(root.rglob("*.xex"), key=lambda p: (len(p.parts), p.name.lower() != "default.xex"))
    return found[0] if found else None


class Ingest(Stage):
    name = "ingest"
    title = "Extraer el disco"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        src = ws.source
        if src is None or not src.exists():
            return StageResult(Status.FAILED, notes=[f"input not found: {src}"])
        state = ws.load_state()
        existing = find_default_xex(ws.disc)
        if existing and state.get("source") == str(src):
            return StageResult(Status.OK, notes=["disc already extracted"])

        if src.is_dir():
            shutil.copytree(src, ws.disc, dirs_exist_ok=True)
            note = f"copied folder {src}"
        elif src.suffix.lower() == ".xex":
            shutil.copy2(src, ws.disc / "default.xex")
            note = "single XEX (no disc data: the game will need its files at runtime)"
        else:
            note = self._extract_image(ws, opts, src)
            if note is None:
                return StageResult(
                    Status.FAILED,
                    issues=[Issue("ingest.unknown_container", self.name, Severity.BLOCKS_BUILD,
                                  f"{src.name} is not an XDVDFS image and rexglue vfs dump failed",
                                  files=[str(self.log_path(ws))])],
                )

        xex = find_default_xex(ws.disc)
        if xex is None:
            return StageResult(Status.FAILED, notes=["no .xex found in the extracted files"])
        state.update(source=str(src), xex=str(xex))
        ws.save_state(state)
        return StageResult(Status.OK, notes=[note, f"entrypoint: {xex.relative_to(ws.disc)}"])

    def _extract_image(self, ws: Workspace, opts: Options, src: Path) -> str | None:
        try:
            with xdvdfs.Xdvdfs.open(src) as image:
                count = image.extract(ws.disc)
            return f"XDVDFS image: {count} files (partition at 0x{image.partition:X})"
        except xdvdfs.XdvdfsError:
            pass
        # STFS (CON/LIVE/PIRS) and SVOD (Games on Demand) packages: let ReXGlue do it.
        rexglue = tool("rexglue", "X360_REXGLUE")
        if self.require_tool(rexglue):
            return None
        code, _ = self.run_tool(ws, opts, [rexglue, "vfs", "dump", src, ws.disc])
        return "package extracted with rexglue vfs dump" if code == 0 else None
