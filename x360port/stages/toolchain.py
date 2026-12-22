"""Stages 5-10: thin wrappers over the external toolchain.

They are runnable today in ``--dry-run`` mode (they log the commands they
would run) and become real as the runtime and Android build land (roadmap
phase 1). Each one maps a failure to an issue kind so the right agent picks it up.
"""

from __future__ import annotations

import os
import pathlib
import re
import shutil
import time
import tomllib

from x360port.issues import Issue, Severity
from x360port.stages.base import TIMED_OUT, Options, Stage, StageResult, Status
from x360port.stages.project import write_project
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
        write_project(ws)
        build = ws.project / "out" / "host"
        env = dict(os.environ, X360_SLOT=ws.slot)
        cmds = [
            ["cmake", "-S", ws.project, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=RelWithDebInfo",
             "-DCMAKE_C_COMPILER=clang", "-DCMAKE_CXX_COMPILER=clang++"],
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
        exe = ws.project / "out" / "host" / (ws.slot + (".exe" if os.name == "nt" else ""))
        if not exe.exists() and not opts.dry_run:
            return StageResult(Status.FAILED, notes=[f"no host binary at {exe}"])
        out_dir = ws.root / "boot"
        out_dir.mkdir(exist_ok=True)
        # TODO(fase 2): press buttons, take captures and classify hung / black frames.
        cmd = [exe, f"--title.game_root={ws.disc}", f"--app.user_root={out_dir / 'user'}",
               f"--app.log_root={out_dir / 'logs'}", f"--gpu.xenos.dump_shaders={out_dir / 'shaders'}"]
        code, out = self.run_tool(ws, opts, cmd, cwd=out_dir, timeout=opts.seconds)
        issues = classify_boot(out, self.name)
        if code not in (0, TIMED_OUT):  # TIMED_OUT: still running when we stopped it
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


def rexglue_sources() -> pathlib.Path:
    return pathlib.Path(os.environ.get("X360_REXSDK_DIR") or REPO_ROOT / "third_party" / "src" / "rexglue-sdk")


class BuildAndroid(Stage):
    name = "build-android"
    title = "Compilar para Android (arm64-v8a)"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        ndk = os.environ.get("ANDROID_NDK_HOME") or os.environ.get("ANDROID_NDK_ROOT")
        if not ndk and not opts.dry_run:
            return StageResult(Status.FAILED, notes=["set ANDROID_NDK_HOME (NDK r29 or newer: ReXGlue needs clang 20)"])
        # No prebuilt SDK exists for Android: it is built from source, with our patch, in the same tree.
        sdk = rexglue_sources()
        if not (sdk / "CMakeLists.txt").exists() and not opts.dry_run:
            return StageResult(Status.FAILED, notes=[f"no ReXGlue sources at {sdk}: run tools/fetch-deps.sh"])
        rexglue = tool("rexglue", "X360_REXGLUE")  # codegen runs on this machine, not on the phone
        write_project(ws)
        build = ws.project / "out" / "android-arm64"
        cmds = [
            ["cmake", "-S", ws.project, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
             f"-DCMAKE_TOOLCHAIN_FILE={ndk}/build/cmake/android.toolchain.cmake",
             "-DANDROID_ABI=arm64-v8a", "-DANDROID_PLATFORM=android-29", "-DANDROID_STL=c++_shared",
             f"-DREXSDK_DIR={sdk.as_posix()}", f"-DREXGLUE_HOST_TOOL={pathlib.Path(rexglue).as_posix()}",
             "-DREXGLUE_ENABLE_TRACY=OFF"],
            ["cmake", "--build", build, "--target", ws.slot],
        ]
        for cmd in cmds:
            code, out = self.run_tool(ws, opts, cmd)
            if code != 0:
                return _failed(self, ws, "android.build", Severity.BLOCKS_BUILD, "Android build failed", out)
        if not opts.dry_run:
            stl = next(pathlib.Path(ndk).glob("toolchains/llvm/prebuilt/*/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so"))
            shutil.copy2(stl, build)
        return StageResult(Status.OK)


def runtime_args(slot_dir: pathlib.Path) -> list[str]:
    """Runtime options the slot's game.toml asks for, as command line arguments."""
    config = slot_dir / "game.toml"
    if not config.exists():
        return []
    runtime = tomllib.loads(config.read_text(encoding="utf-8")).get("runtime", {})
    limit = runtime.get("fps_limit")
    return [f"--gpu.vulkan.swap_limit={limit}"] if limit else []


class Package(Stage):
    name = "package"
    title = "Empaquetar el APK"

    def run(self, ws: Workspace, opts: Options) -> StageResult:
        android = REPO_ROOT / "android"
        gradlew = android / ("gradlew.bat" if os.name == "nt" else "gradlew")
        libs = ws.project / "out" / "android-arm64"
        sdl = rexglue_sources() / "thirdparty/sdl3/android-project/app/src/main/java"
        cmd = [gradlew if gradlew.exists() else "gradle", "-p", android, "assembleRelease",
               f"-Px360.slot={ws.slot}", f"-Px360.label={ws.label}", f"-Px360.package={ws.package_name}",
               f"-Px360.nativeDir={libs}", f"-Px360.sdlJava={sdl}",
               f"-Px360.args={' '.join(runtime_args(ws.slot_dir))}"]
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
        # TODO(fase 3): FPS and per-thread CPU.
        files = f"/sdcard/Android/data/{ws.package_name}/files"
        out_dir = ws.root / "phone"
        out_dir.mkdir(exist_ok=True)

        def shell(*args: str) -> tuple[int, str]:
            return self.run_tool(ws, opts, [adb, "shell", *args])

        if shell("ls", f"{files}/game.iso")[0] != 0:
            return StageResult(Status.FAILED, notes=[
                "the game image is not on the device: pick it in the app, or",
                f"adb push <game.iso> {files}/game.iso"])
        shell("am", "force-stop", ws.package_name)
        self.run_tool(ws, opts, [adb, "logcat", "-c"])
        shell("am", "start", "-n", f"{ws.package_name}/com.androidx360.launcher.LauncherActivity",
              "--ez", "play", "true")
        alive = True
        for shot in range(max(1, opts.seconds // 10)):
            if not opts.dry_run:
                time.sleep(10)
            shell("screencap", "-p", "/data/local/tmp/x360.png")
            self.run_tool(ws, opts, [adb, "pull", "/data/local/tmp/x360.png", out_dir / f"{shot:02}.png"])
            alive = shell("pidof", f"{ws.package_name}:game")[0] == 0
            if not alive:
                break
        code, log = self.run_tool(ws, opts, [adb, "logcat", "-d"])
        self.run_tool(ws, opts, [adb, "pull", f"{files}/logs", out_dir])
        shell("am", "force-stop", ws.package_name)
        issues = classify_boot(log, self.name)
        if not alive:
            crash = [line for line in log.splitlines() if "DEBUG" in line or "AndroidRuntime" in line]
            issues.append(Issue("runtime.crash", self.name, Severity.BLOCKS_BOOT, "the game closed on the device",
                                evidence=crash[-40:], files=[str(self.log_path(ws)), str(out_dir)]))
        return StageResult(Status.NEEDS_WORK if issues else Status.OK, issues=issues,
                           notes=[f"screenshots and logs: {out_dir}"])
