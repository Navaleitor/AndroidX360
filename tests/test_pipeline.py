import json
import shutil
import tempfile
import tomllib
import pathlib
import unittest
from pathlib import Path

from tests.fixtures import make_iso, make_xex
from x360port import pipeline
from x360port.agents import roles, runner
from x360port.issues import Issue, Severity
from x360port.stages import Options
from x360port.stages.codegen import find_dll_modules, manifest_text, parse_analysis_errors
from x360port.workspace import Workspace

CODEGEN_OUTPUT = """\
=== ANALYSIS ERRORS ===
UnresolvedCall (1):
  0x82001234 from 0x82000F00: bl 0x82001234 from 0x82000F00 has a target in no function
Total: 1 errors
"""


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        iso = self.tmp / "game.iso"
        iso.write_bytes(make_iso({"default.xex": make_xex()}))
        self.ws = Workspace(self.tmp / "work", "zz_test_slot", "Test", iso)

    def tearDown(self):
        shutil.rmtree(self.tmp)
        shutil.rmtree(self.ws.slot_dir, ignore_errors=True)

    def test_dry_run_reaches_package(self):
        report = pipeline.run(self.ws, Options(dry_run=True), stop="package", echo=lambda *_: None)
        statuses = {k: v.status.value for k, v in report.stages.items()}
        self.assertEqual(statuses["ingest"], "ok")
        self.assertEqual(statuses["inspect"], "ok")
        self.assertEqual(statuses["slot"], "ok")
        self.assertIn(statuses["codegen"], ("ok",))
        xex_json = json.loads((self.ws.root / "xex.json").read_text())
        self.assertEqual(xex_json["title_id"], "41560817")
        game_toml = (self.ws.slot_dir / "game.toml").read_text()
        self.assertIn('title_id = "41560817"', game_toml)
        manifest = (self.ws.project / "zz_test_slot_manifest.toml").read_text()
        self.assertIn("overrides/functions.toml", manifest)
        self.assertTrue(self.ws.report_md.exists())

    def test_dll_modules_go_into_the_manifest(self):
        disc = self.tmp / "disc"
        (disc / "bin").mkdir(parents=True)
        entry = disc / "default.xex"
        entry.write_bytes(make_xex(flags=0x1))
        (disc / "other.xex").write_bytes(make_xex(flags=0x1))  # another executable, not a DLL
        (disc / "bin" / "Game.xex.dll").write_bytes(make_xex(base=0x88000000, flags=0x9))
        (disc / "data.dll").write_bytes(b"not a xex")
        modules = find_dll_modules(disc, entry)
        self.assertEqual(modules, ["bin/Game.xex.dll"])
        manifest = tomllib.loads(manifest_text(self.ws, "default.xex", ["o.toml"], modules))
        self.assertEqual(manifest["includes"], ["o.toml"])
        self.assertEqual(manifest["modules"], [{
            "file_path": "../disc/bin/Game.xex.dll", "guest_path": "game:\\bin\\Game.xex.dll",
            "out_directory_path": "generated/game_xex"}])

    def test_codegen_errors_become_issues(self):
        issues = parse_analysis_errors(CODEGEN_OUTPUT, "codegen")
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].kind, "codegen.branch_unresolved")
        self.assertEqual(issues[0].address, 0x82001234)
        self.assertEqual(roles.role_for(issues[0].kind).name, "ppc-analyst")

    def test_agent_task(self):
        self.ws.ensure()
        issue = Issue("runtime.stub_called", "boot-test", Severity.BLOCKS_BOOT, "game called stub XamFoo")
        (path,) = runner.write_tasks(self.ws, [issue])
        text = path.read_text()
        self.assertIn("Rol: kernel", text)
        self.assertIn("games/zz_test_slot/src/", text)
        self.assertIn("--from build-host", text)

    def test_issue_roundtrip(self):
        issue = Issue("gpu.black_frames", "boot-test", Severity.VISUAL, "black", address=0x82000010)
        again = Issue.from_json(issue.to_json())
        self.assertEqual(again.id, issue.id)
        self.assertEqual(again.address, 0x82000010)


class RuntimeArgsTest(unittest.TestCase):
    def test_slot_runtime_options_become_arguments(self):
        from x360port.stages.toolchain import runtime_args

        with tempfile.TemporaryDirectory() as folder:
            slot = pathlib.Path(folder)
            self.assertEqual(runtime_args(slot), [])
            (slot / "game.toml").write_text("[runtime]\nfps_limit = 30\n", encoding="utf-8")
            self.assertEqual(runtime_args(slot), ["--gpu.vulkan.swap_limit=30"])

    def test_spin_hints_become_one_back_off(self):
        from x360port.stages.project import slow_down_spins

        source = "DEFINE_REX_FUNC(a) {\n\t// db16cyc \n\t// db16cyc \n\tgoto a;\n}\n"
        slowed = slow_down_spins(source)
        self.assertEqual(slowed.count("\tx360_spin_wait();"), 1)
        self.assertEqual(slow_down_spins(slowed), slowed)


if __name__ == "__main__":
    unittest.main()
