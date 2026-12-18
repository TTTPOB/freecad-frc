"""Domain errors shared by every module.

Each error class fixes the process exit code. ``code`` is a stable
machine-readable slug, ``stage`` names the step that failed, and ``details``
carries extra JSON fields (for example FreeCAD's stdout/stderr).
Modules raise these; only ``frc.output`` renders them.
"""

from typing import Any


class FrcError(Exception):
    exit_code = 7

    def __init__(self, code: str, message: str, *, stage: str, **details: Any):
        super().__init__(message)
        self.code = code
        self.message = message
        self.stage = stage
        self.details = details


class FreeCADError(FrcError):
    """FreeCAD replied with ``status: error`` (not necessarily an exception)."""

    exit_code = 1


class UsageError(FrcError):
    exit_code = 2


class ConnectError(FrcError):
    """Could not connect before sending anything (DNS, refused, connect timeout)."""

    exit_code = 3


class ReplyTimeout(FrcError):
    """Connected, then timed out writing or reading: execution outcome unknown."""

    exit_code = 4


class ConfigError(FrcError):
    """Configuration, session state, or instance selection failed."""

    exit_code = 5


class ReplyError(FrcError):
    """Reply missing, truncated, or malformed, or transport broke: outcome unknown."""

    exit_code = 6


class LocalError(FrcError):
    """Local input, output, disk, or installation failure."""

    exit_code = 7
