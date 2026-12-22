"""Which agent handles which issue kind, and what it may touch."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Role:
    name: str
    prompt: str  # file in x360port/agents/prompts/
    prefixes: tuple[str, ...]  # issue kinds it handles (prefix match)
    writable: tuple[str, ...]  # paths it may change; {slot} is replaced
    rerun_from: str  # stage to run again after a fix


ROLES = [
    Role("ppc-analyst", "ppc_analyst.md", ("codegen.",),
         ("games/{slot}/overrides/", "games/{slot}/NOTES.md"), "codegen"),
    Role("kernel", "kernel.md", ("build.missing_import", "runtime.stub_called"),
         ("runtime/", "games/{slot}/src/", "games/{slot}/NOTES.md"), "build-host"),
    Role("debugger", "debugger.md", ("runtime.crash", "runtime.hang", "build.compile_error"),
         ("games/{slot}/", "runtime/"), "build-host"),
    Role("graphics", "graphics.md", ("gpu.",),
         ("games/{slot}/", "runtime/src/gpu/"), "build-host"),
    Role("shaders", "shaders.md", ("shaders.",),
         ("games/{slot}/data/shaders/", "games/{slot}/NOTES.md"), "shaders"),
    Role("android", "android.md", ("android.",),
         ("android/", "runtime/", "games/{slot}/"), "build-android"),
]

TRIAGE = Role("triage", "triage.md", ("",), ("games/{slot}/NOTES.md",), "ingest")


def role_for(kind: str) -> Role:
    for role in ROLES:
        if any(kind.startswith(p) for p in role.prefixes):
            return role
    return TRIAGE
