"""Stages 5-10: thin wrappers over the external toolchain.

They are runnable today in ``--dry-run`` mode (they log the commands they
would run) and become real as the runtime and Android build land (roadmap
phase 1). Each one maps a failure to an issue kind so the right agent picks it up.
"""

from __future__ import annotations

import os
import re

from x360port.issues import Issue, Severity
from x360port.stages.base import Options, Stage, StageResult, Status
from x360port.workspace import REPO_ROOT, Workspace, tool


def _failed(stage: Stage, ws: Workspace, kind: str, severity: Severity, summary: str, out: str) -> StageResult:
    tail = [line for line in out.splitlines() if line.strip()][-30:]
    return StageResult(Status.NEEDS_WORK, issues=[
        Issue(kind, stage.name, severity, summary, evidence=tail, files=[str(stage.log_path(ws))])
    ])


class Shaders(Stage):
    name = "shaders"
    title = "Traducir shaders"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        xenos = tool("XenosRecomp", "X360_XENOSRECOMP")
        if (err := self.require_tool(xenos)) and not opts.dry_run:
            return StageResult(Status.SKIPPED, notes=[err, "shaders will be translated at runtime only"])
        out_dir = ws.slot_dir / "data" / "shaders"
        out_dir.mkdir(parents=True, exist_ok=True)
        # XenosRecomp scans every file for shader containers. Games that compress
        # their archives yield none here; the boot test's shader dump fills the gap.
        code, out = self.run_tool(ws, opts, [xenos, ws.disc, out_dir / "shader_cache.cpp",
                                             REPO_ROOT / "runtime" / "include" / "x360" / "shader_common.h"])
        if code != 0:
            return _failed(self, ws, "shaders.translate_failed", Severity.VISUAL, "XenosRecomp failed", out)
        return StageResult(Status.OK)


class BuildHost(Stage):
    name = "build-host"
    title = "Compilar para el PC"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        build = ws.project / "out" / "host"
        env = dict(os.environ, X360_SLOT=ws.slot)
        cmds = [
            ["cmake", "-S", ws.project, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=RelWithDebInfo",
             f"-DX360_SLOT_DIR={ws.slot_dir}"],
            ["cmake", "--build", build],
        ]
        for cmd in cmds:
            code, out = self.run_tool(ws, opts, cmd, env=env)
            if code != 0:
                return _failed(self, ws, classify_build_error(out), Severity.BLOCKS_BUILD, "host build failed", out)
        return StageResult(Status.OK)


def classify_build_error(out: str) -> str:
    if re.search(r"undefined (reference|symbol).*__imp__", out):
        return "build.missing_import"
    if "XD3D_" in out or "D3D" in out and "undeclared" in out:
        return "gpu.d3d_not_found"
    return "build.compile_error"


class BootTest(Stage):
    name = "boot-test"
    title = "Arranque de prueba en el PC"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        exe = ws.project / "out" / "host" / ws.slot
        if not exe.exists() and not opts.dry_run:
            return StageResult(Status.FAILED, notes=[f"no host binary at {exe}"])
        out_dir = ws.root / "boot"
        out_dir.mkdir(exist_ok=True)
        env = dict(os.environ, X360_GAME_DIR=str(ws.disc), X360_AUTOPRESS="1",
                   X360_SHADER_DUMP=str(out_dir / "shaders"), X360_CAPTURE_DIR=str(out_dir / "cap"))
        # TODO(fase 2): run with a timeout, take captures, classify like
        # running / hung / crashed / black frames, and parse stub-call lines.
        code, out = self.run_tool(ws, opts, ["timeout", str(opts.seconds), exe], env=env)
        issues = classify_boot(out, self.name)
        if code not in (0, 124):  # 124: timeout, i.e. still running when we stopped it
            issues.append(Issue("runtime.crash", self.name, Severity.BLOCKS_BOOT,
                                f"game exited with {code}", evidence=out.splitlines()[-40:],
                                files=[str(self.log_path(ws))]))
        return StageResult(Status.NEEDS_WORK if issues else Status.OK, issues=issues)


STUB_CALL = re.compile(r"not implemented: (\w+)")


def classify_boot(out: str, stage: str) -> list[Issue]:
    issues = []
    for name in sorted(set(STUB_CALL.findall(out))):
        issues.append(Issue("runtime.stub_called", stage, Severity.BLOCKS_BOOT,
                            f"game called stub {name}", evidence=[f"not implemented: {name}"]))
    if "shader cache miss" in out:
        issues.append(Issue("shaders.missing", stage, Severity.VISUAL, "shaders missing from the cache"))
    return issues


class BuildAndroid(Stage):
    name = "build-android"
    title = "Compilar para Android (arm64-v8a)"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        ndk = os.environ.get("ANDROID_NDK_HOME") or os.environ.get("ANDROID_NDK_ROOT")
        if not ndk and not opts.dry_run:
            return StageResult(Status.FAILED, notes=["set ANDROID_NDK_HOME (NDK r27 or newer)"])
        build = ws.project / "out" / "android-arm64"
        cmds = [
            ["cmake", "-S", ws.project, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
             f"-DCMAKE_TOOLCHAIN_FILE={ndk}/build/cmake/android.toolchain.cmake",
             "-DANDROID_ABI=arm64-v8a", "-DANDROID_PLATFORM=android-29", f"-DX360_SLOT_DIR={ws.slot_dir}"],
            ["cmake", "--build", build],
        ]
        for cmd in cmds:
            code, out = self.run_tool(ws, opts, cmd)
            if code != 0:
                return _failed(self, ws, "android.build", Severity.BLOCKS_BUILD, "Android build failed", out)
        return StageResult(Status.OK)


class Package(Stage):
    name = "package"
    title = "Empaquetar el APK"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        android = REPO_ROOT / "android"
        gradlew = android / ("gradlew.bat" if os.name == "nt" else "gradlew")
        lib = ws.project / "out" / "android-arm64" / "libgame.so"
        cmd = [gradlew if gradlew.exists() else "gradle", "-p", android, "assembleRelease",
               f"-Px360.slot={ws.slot}", f"-Px360.label={ws.label}", f"-Px360.package={ws.package_name}",
               f"-Px360.nativeLib={lib}", f"-Px360.slotDir={ws.slot_dir}"]
        code, out = self.run_tool(ws, opts, cmd)
        if code != 0:
            return _failed(self, ws, "android.build", Severity.BLOCKS_BUILD, "Gradle packaging failed", out)
        return StageResult(Status.OK, notes=[f"APK: android/app/build/outputs/apk/release/ ({ws.package_name})"])


class PhoneTest(Stage):
    name = "phone-test"
    title = "Probar en el móvil (adb)"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        if not opts.phone:
            return StageResult(Status.SKIPPED, notes=["use --phone to test on a connected device"])
        adb = tool("adb", "ADB")
        if (err := self.require_tool(adb)) and not opts.dry_run:
            return StageResult(Status.FAILED, notes=[err])
        apk = REPO_ROOT / "android" / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
        code, out = self.run_tool(ws, opts, [adb, "install", "-r", apk])
        if code != 0:
            return _failed(self, ws, "android.install", Severity.BLOCKS_BOOT, "adb install failed", out)
        # TODO(fase 3): push the disc if missing, launch without the launcher,
        # screenshots every 10 s, pull logcat + crash.txt, FPS and per-thread CPU.
        return StageResult(Status.OK)
