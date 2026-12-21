"""Command line: ``python -m x360port <command>``.

    port   <juego> --work DIR --slot NAME [--label "Nombre"]   todas las etapas
    agents <juego> --work DIR --slot NAME [--execute]           bucle de arreglo con agentes
    xex    <default.xex>                                        lee la cabecera
    iso    <juego.iso> [--extract DIR]                          lista o extrae el disco
    stages                                                      lista las etapas
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from x360port import pipeline
from x360port.agents import runner
from x360port.formats import xdvdfs, xex
from x360port.stages import STAGE_NAMES, STAGES, Options
from x360port.workspace import Workspace, check_slot_name


def _port_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("game", nargs="?", type=Path, help="ISO, carpeta del disco o default.xex")
    p.add_argument("--work", type=Path, required=True, help="carpeta de trabajo (fuera del repo)")
    p.add_argument("--slot", required=True, help="nombre de la ranura: minúsculas, cifras y _")
    p.add_argument("--label", help="nombre visible de la app")
    p.add_argument("--from", dest="start", choices=STAGE_NAMES)
    p.add_argument("--to", dest="stop", choices=STAGE_NAMES)
    p.add_argument("--keep-going", action="store_true", help="sigue tras una etapa con incidencias")
    p.add_argument("--seconds", type=int, default=300, help="duración de la prueba de arranque")
    p.add_argument("--phone", action="store_true", help="prueba en el móvil conectado por adb")
    p.add_argument("--dry-run", action="store_true", help="escribe los comandos externos sin ejecutarlos")


def _workspace(args) -> Workspace:
    slot = check_slot_name(args.slot)
    ws = Workspace(args.work.resolve(), slot, args.label or slot.replace("_", " ").title(),
                   args.game.resolve() if args.game else None)
    if ws.source is None:
        ws.source = Path(ws.load_state().get("source", "")) or None
    return ws


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="x360port", description="Xbox 360 → APK nativo")
    sub = parser.add_subparsers(dest="cmd", required=True)
    _port_args(sub.add_parser("port", help="ejecuta el pipeline"))
    agents = sub.add_parser("agents", help="pipeline + agentes hasta que no queden incidencias")
    _port_args(agents)
    agents.add_argument("--execute", action="store_true", help="lanza los agentes (si no, solo escribe las tareas)")
    agents.add_argument("--rounds", type=int, default=10)
    p_xex = sub.add_parser("xex", help="muestra la cabecera de un XEX")
    p_xex.add_argument("path", type=Path)
    p_iso = sub.add_parser("iso", help="lista o extrae una imagen XDVDFS")
    p_iso.add_argument("path", type=Path)
    p_iso.add_argument("--extract", type=Path)
    sub.add_parser("stages", help="lista las etapas")
    args = parser.parse_args(argv)

    if args.cmd == "stages":
        for i, stage in enumerate(STAGES, 1):
            print(f"{i:2}. {stage.name:14} {stage.title}")
        return 0
    if args.cmd == "xex":
        print(json.dumps(xex.parse_file(args.path).to_json(), indent=2))
        return 0
    if args.cmd == "iso":
        with xdvdfs.Xdvdfs.open(args.path) as image:
            if args.extract:
                print(f"{image.extract(args.extract)} files extracted")
            else:
                for entry in image.entries():
                    print(f"{'d' if entry.is_dir else '-'} {entry.size:12} {entry.path}")
        return 0

    ws = _workspace(args)
    opts = Options(seconds=args.seconds, phone=args.phone, dry_run=args.dry_run)
    if args.cmd == "port":
        report = pipeline.run(ws, opts, start=args.start, stop=args.stop, keep_going=args.keep_going)
    else:
        report = runner.fix_loop(ws, opts, execute=args.execute, max_rounds=args.rounds)
    print(f"\nInforme: {ws.report_md}")
    return 0 if not report.open_issues and all(
        r.status.value in ("ok", "skipped") for r in report.stages.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
