"""Decoupled ``tmux`` profile, ``capture-pane``, and control-mode integration."""

from __future__ import annotations

import importlib
import typing as t

if t.TYPE_CHECKING:
    from libvt.contrib.tmux.capture import (
        TMUX_METADATA_FORMAT,
        CaptureCompleteness,
        CaptureInput,
        TmuxCaptureCommand,
        TmuxCaptureResult,
        TmuxLineFlags,
        TmuxPaneMetadata,
        build_tmux_capture_command,
        decode_tmux_capture,
        parse_flagged_line,
    )
    from libvt.contrib.tmux.control import (
        TmuxAttachPhase,
        TmuxCommandBlock,
        TmuxContinue,
        TmuxControlEvent,
        TmuxControlParser,
        TmuxExit,
        TmuxExtendedOutput,
        TmuxLayoutChange,
        TmuxNotification,
        TmuxOutput,
        TmuxPaneSync,
        TmuxPause,
        TmuxSubscriptionChanged,
        unescape_tmux_control_output,
    )
    from libvt.contrib.tmux.profile import (
        TMUX_CAPTURE_POLICY,
        TMUX_OBSERVER_POLICY,
        TMUX_PROFILE,
        parse_tmux_version,
        tmux_profile,
    )

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "CaptureCompleteness": ("libvt.contrib.tmux.capture", "CaptureCompleteness"),
    "CaptureInput": ("libvt.contrib.tmux.capture", "CaptureInput"),
    "TMUX_CAPTURE_POLICY": ("libvt.contrib.tmux.profile", "TMUX_CAPTURE_POLICY"),
    "TMUX_METADATA_FORMAT": ("libvt.contrib.tmux.capture", "TMUX_METADATA_FORMAT"),
    "TMUX_OBSERVER_POLICY": ("libvt.contrib.tmux.profile", "TMUX_OBSERVER_POLICY"),
    "TMUX_PROFILE": ("libvt.contrib.tmux.profile", "TMUX_PROFILE"),
    "TmuxAttachPhase": ("libvt.contrib.tmux.control", "TmuxAttachPhase"),
    "TmuxCaptureCommand": ("libvt.contrib.tmux.capture", "TmuxCaptureCommand"),
    "TmuxCaptureResult": ("libvt.contrib.tmux.capture", "TmuxCaptureResult"),
    "TmuxCommandBlock": ("libvt.contrib.tmux.control", "TmuxCommandBlock"),
    "TmuxContinue": ("libvt.contrib.tmux.control", "TmuxContinue"),
    "TmuxControlEvent": ("libvt.contrib.tmux.control", "TmuxControlEvent"),
    "TmuxControlParser": ("libvt.contrib.tmux.control", "TmuxControlParser"),
    "TmuxExit": ("libvt.contrib.tmux.control", "TmuxExit"),
    "TmuxExtendedOutput": ("libvt.contrib.tmux.control", "TmuxExtendedOutput"),
    "TmuxLayoutChange": ("libvt.contrib.tmux.control", "TmuxLayoutChange"),
    "TmuxLineFlags": ("libvt.contrib.tmux.capture", "TmuxLineFlags"),
    "TmuxNotification": ("libvt.contrib.tmux.control", "TmuxNotification"),
    "TmuxOutput": ("libvt.contrib.tmux.control", "TmuxOutput"),
    "TmuxPaneMetadata": ("libvt.contrib.tmux.capture", "TmuxPaneMetadata"),
    "TmuxPaneSync": ("libvt.contrib.tmux.control", "TmuxPaneSync"),
    "TmuxPause": ("libvt.contrib.tmux.control", "TmuxPause"),
    "TmuxSubscriptionChanged": (
        "libvt.contrib.tmux.control",
        "TmuxSubscriptionChanged",
    ),
    "build_tmux_capture_command": (
        "libvt.contrib.tmux.capture",
        "build_tmux_capture_command",
    ),
    "decode_tmux_capture": ("libvt.contrib.tmux.capture", "decode_tmux_capture"),
    "parse_flagged_line": ("libvt.contrib.tmux.capture", "parse_flagged_line"),
    "parse_tmux_version": ("libvt.contrib.tmux.profile", "parse_tmux_version"),
    "tmux_profile": ("libvt.contrib.tmux.profile", "tmux_profile"),
    "unescape_tmux_control_output": (
        "libvt.contrib.tmux.control",
        "unescape_tmux_control_output",
    ),
}

__all__ = [
    "TMUX_CAPTURE_POLICY",
    "TMUX_METADATA_FORMAT",
    "TMUX_OBSERVER_POLICY",
    "TMUX_PROFILE",
    "CaptureCompleteness",
    "CaptureInput",
    "TmuxAttachPhase",
    "TmuxCaptureCommand",
    "TmuxCaptureResult",
    "TmuxCommandBlock",
    "TmuxContinue",
    "TmuxControlEvent",
    "TmuxControlParser",
    "TmuxExit",
    "TmuxExtendedOutput",
    "TmuxLayoutChange",
    "TmuxLineFlags",
    "TmuxNotification",
    "TmuxOutput",
    "TmuxPaneMetadata",
    "TmuxPaneSync",
    "TmuxPause",
    "TmuxSubscriptionChanged",
    "build_tmux_capture_command",
    "decode_tmux_capture",
    "parse_flagged_line",
    "parse_tmux_version",
    "tmux_profile",
    "unescape_tmux_control_output",
]


def __getattr__(name: str) -> object:
    """Resolve lazy ``libvt.contrib.tmux`` re-exports on first access.

    References
    ----------
    - `PEP 562 — Module __getattr__ and __dir__
      <https://peps.python.org/pep-0562/>`__

    Examples
    --------
    >>> import libvt.contrib.tmux
    >>> libvt.contrib.tmux.parse_tmux_version("3.8a")
    (3, 8)
    """
    target = _LAZY_EXPORTS.get(name)
    if target is None:
        msg = f"module {__name__!r} has no attribute {name!r}"
        raise AttributeError(msg)
    mod_name, attr_name = target
    val = getattr(importlib.import_module(mod_name), attr_name)
    globals()[name] = val
    return val


def __dir__() -> list[str]:
    """Return module attributes including lazy ``__all__`` exports.

    References
    ----------
    - `PEP 562 — Module __getattr__ and __dir__
      <https://peps.python.org/pep-0562/>`__

    Examples
    --------
    >>> import libvt.contrib.tmux
    >>> "tmux_profile" in dir(libvt.contrib.tmux)
    True
    """
    return sorted({*globals(), *__all__})
