"""x360port: pipeline that turns an Xbox 360 disc into a native Android APK.

The pipeline is a list of idempotent stages (see ``x360port.stages``). Each stage
reports a status and a list of classified issues; issues are what the agent layer
(``x360port.agents``) works on.
"""

__version__ = "0.1.0"
