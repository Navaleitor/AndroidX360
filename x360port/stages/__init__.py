"""Ordered list of pipeline stages."""

from x360port.stages.base import Options, Stage, StageResult, Status
from x360port.stages.codegen import Codegen
from x360port.stages.ingest import Ingest
from x360port.stages.inspect import Inspect
from x360port.stages.slot import Slot
from x360port.stages.toolchain import BootTest, BuildAndroid, BuildHost, Package, PhoneTest, Shaders

STAGES: list[Stage] = [
    Ingest(), Inspect(), Slot(), Codegen(), Shaders(), BuildHost(), BootTest(), BuildAndroid(), Package(), PhoneTest(),
]
STAGE_NAMES = [s.name for s in STAGES]

__all__ = ["STAGES", "STAGE_NAMES", "Options", "Stage", "StageResult", "Status"]
