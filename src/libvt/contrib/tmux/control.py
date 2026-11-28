r"""``tmux -CC`` control-mode byte-stream unescaping."""

from __future__ import annotations

import collections.abc
import re

_OCTAL_ESCAPE_RE = re.compile(rb"\\([0-3][0-7]{2})")


def unescape_tmux_control_output(data: collections.abc.Buffer | str) -> bytes:
    r"""Decode ``tmux -CC`` ``%output`` octal escapes into raw PTY bytes.

    ``tmux`` control mode escapes bytes ``< 0x20`` and backslash (``0x5c`` ->
    ``\134``) as three-digit octal sequences ``\ooo`` while passing printable
    ASCII and UTF-8 bytes verbatim (including split multi-byte UTF-8 sequences).

    Parameters
    ----------
    data : collections.abc.Buffer | str
        Escaped payload following ``%output %<pane_id>``.

    Returns
    -------
    bytes
        Unescaped raw VT byte stream ready for
        :meth:`~libvt.terminal.Terminal.feed`.

    References
    ----------
    - `tmux/tmux control.c — %output / %extended-output octal encoding (3.8)
      <https://github.com/tmux/tmux/blob/3.8/control.c#L818-L841>`__

    Examples
    --------
    >>> from libvt.contrib.tmux.control import unescape_tmux_control_output
    >>> unescape_tmux_control_output(r"\033[32mok\033[0m\015\012")
    b'\x1b[32mok\x1b[0m\r\n'
    """
    raw = (
        data.encode("utf-8", errors="surrogateescape")
        if isinstance(data, str)
        else bytes(data)
    )
    if b"\\" not in raw:
        return raw
    return _OCTAL_ESCAPE_RE.sub(lambda m: bytes((int(m.group(1), 8),)), raw)


__all__ = [
    "unescape_tmux_control_output",
]
