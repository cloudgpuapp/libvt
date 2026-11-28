"""Terminal cell colors, SGR attributes, and hyperlink metadata."""

from __future__ import annotations

import enum
from dataclasses import dataclass

from libvt.config import ColorScheme


class AnsiColor(enum.IntEnum):
    """Standard and bright ECMA-48 / aixterm 16-color palette indices."""

    BLACK = 0
    RED = 1
    GREEN = 2
    YELLOW = 3
    BLUE = 4
    MAGENTA = 5
    CYAN = 6
    WHITE = 7
    BRIGHT_BLACK = 8
    BRIGHT_RED = 9
    BRIGHT_GREEN = 10
    BRIGHT_YELLOW = 11
    BRIGHT_BLUE = 12
    BRIGHT_MAGENTA = 13
    BRIGHT_CYAN = 14
    BRIGHT_WHITE = 15


@dataclass(frozen=True, slots=True)
class IndexedColor:
    """256-color palette entry (``SGR 38;5;n`` / ``SGR 48;5;n``).

    Attributes
    ----------
    index : int
        Palette index in ``0..255``. Kept distinct from :class:`AnsiColor` for
        indices ``0..15`` so ``SGR 38;5;1`` round-trips separately from
        ``SGR 31``.
    """

    index: int

    def __post_init__(self) -> None:
        """Validate that ``index`` falls within ``0..255``."""
        if not 0 <= self.index <= 255:
            msg = f"IndexedColor index must be in 0..255, got {self.index}"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class RgbColor:
    """24-bit direct RGB color (``SGR 38;2;r;g;b`` / ``SGR 38:2::r:g:b``).

    Attributes
    ----------
    r : int
        Red channel in ``0..255``.
    g : int
        Green channel in ``0..255``.
    b : int
        Blue channel in ``0..255``.
    """

    r: int
    g: int
    b: int

    def __post_init__(self) -> None:
        """Validate that all RGB channels fall within ``0..255``."""
        if not (0 <= self.r <= 255 and 0 <= self.g <= 255 and 0 <= self.b <= 255):
            msg = f"RGB channels must be in 0..255, got ({self.r}, {self.g}, {self.b})"
            raise ValueError(msg)


type Color = AnsiColor | IndexedColor | RgbColor | None


class UnderlineStyle(enum.IntEnum):
    """ITU T.416 / Kitty extended underline styles (``SGR 4:x``)."""

    NONE = 0
    SINGLE = 1
    DOUBLE = 2
    CURLY = 3
    DOTTED = 4
    DASHED = 5


@dataclass(frozen=True, slots=True)
class Hyperlink:
    """``OSC 8`` hyperlink attached to printed cells independent of ``SGR 0``.

    Attributes
    ----------
    uri : str
        Target URI string.
    id : str
        Optional explicit ``id=`` parameter grouping multi-line link spans.
    """

    uri: str
    id: str = ""


@dataclass(frozen=True, slots=True)
class Style:
    """Immutable SGR graphic rendition attributes for a cell or active pen.

    Attributes
    ----------
    fg : Color
        Foreground color, or ``None`` for terminal default foreground.
    bg : Color
        Background color, or ``None`` for terminal default background.
    underline_color : Color
        Underline color (``SGR 58``), or ``None`` to inherit foreground.
    bold : bool
        Bold / increased intensity (``SGR 1``).
    dim : bool
        Faint / decreased intensity (``SGR 2``).
    italic : bool
        Italicized glyph posture (``SGR 3``).
    underline : UnderlineStyle
        Underline style (``SGR 4`` / ``SGR 4:x`` / ``SGR 21``).
    blink : bool
        Blink attribute (``SGR 5`` / ``SGR 6``).
    reverse : bool
        Reverse video foreground/background swap (``SGR 7``).
    hidden : bool
        Concealed / invisible text (``SGR 8``).
    strikethrough : bool
        Crossed-out text (``SGR 9``).
    overline : bool
        Overlined text (``SGR 53``).
    """

    fg: Color = None
    bg: Color = None
    underline_color: Color = None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    underline: UnderlineStyle = UnderlineStyle.NONE
    blink: bool = False
    reverse: bool = False
    hidden: bool = False
    strikethrough: bool = False
    overline: bool = False


DEFAULT_STYLE = Style()

_ANSI_16_RGB: tuple[tuple[int, int, int], ...] = (
    (0, 0, 0),
    (205, 0, 0),
    (0, 205, 0),
    (205, 205, 0),
    (0, 0, 238),
    (205, 0, 205),
    (0, 205, 205),
    (229, 229, 229),
    (127, 127, 127),
    (255, 0, 0),
    (0, 255, 0),
    (255, 255, 0),
    (92, 92, 255),
    (255, 0, 255),
    (0, 255, 255),
    (255, 255, 255),
)
_CUBE_STEPS: tuple[int, ...] = (0, 95, 135, 175, 215, 255)


def _resolve_color_rgb(
    color: Color,
    default_rgb: tuple[int, int, int],
) -> tuple[int, int, int]:
    """Resolve *color* to an 8-bit ``(r, g, b)`` triple using standard xterm256."""
    if color is None:
        return default_rgb
    if isinstance(color, RgbColor):
        return (color.r, color.g, color.b)
    idx = int(color) if isinstance(color, AnsiColor) else color.index
    if idx < 16:
        return _ANSI_16_RGB[idx]
    if idx < 232:
        n = idx - 16
        return (
            _CUBE_STEPS[n // 36],
            _CUBE_STEPS[(n // 6) % 6],
            _CUBE_STEPS[n % 6],
        )
    gray = 8 + (idx - 232) * 10
    return (gray, gray, gray)


@dataclass(frozen=True, slots=True, kw_only=True)
class Appearance:
    """Immutable terminal theme, dynamic colors, and palette overrides.

    Attributes
    ----------
    scheme : ColorScheme
        Active color-scheme preference (``DARK`` or ``LIGHT``).
    fg_rgb : tuple[int, int, int]
        Effective default foreground 8-bit ``(r, g, b)`` color.
    bg_rgb : tuple[int, int, int]
        Effective default background 8-bit ``(r, g, b)`` color.
    cursor_rgb : tuple[int, int, int]
        Effective cursor 8-bit ``(r, g, b)`` color.
    palette_overrides : tuple[tuple[int, tuple[int, int, int]], ...]
        Sorted ``(index, (r, g, b))`` overrides diverging from the base
        256-color xterm palette.
    reverse_video : bool
        ``True`` when DEC mode ``?5`` (:attr:`~libvt.modes.Mode.DECSCNM`)
        inverts screen foreground and background colors.

    References
    ----------
    - `xterm Control Sequences — Dynamic Colors (OSC 4 / 10-12)
      <https://invisible-island.net/xterm/ctlseqs/ctlseqs.html>`__
    - `ghostty-org/ghostty src/terminal/osc/parsers/color.zig (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/osc/parsers/color.zig#L18-L44>`__
    - `ghostty-org/ghostty src/terminal/modes.zig — DECSCNM ?5 (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/modes.zig#L368>`__

    Examples
    --------
    >>> from libvt.config import ColorScheme
    >>> from libvt.style import Appearance
    >>> app = Appearance(scheme=ColorScheme.LIGHT, bg_rgb=(255, 255, 255))
    >>> (app.scheme, app.bg_rgb)
    (<ColorScheme.LIGHT: 2>, (255, 255, 255))
    """

    scheme: ColorScheme = ColorScheme.DARK
    fg_rgb: tuple[int, int, int] = (0xE5, 0xE5, 0xE5)
    bg_rgb: tuple[int, int, int] = (0x1E, 0x1E, 0x1E)
    cursor_rgb: tuple[int, int, int] = (0xE5, 0xE5, 0xE5)
    palette_overrides: tuple[tuple[int, tuple[int, int, int]], ...] = ()
    reverse_video: bool = False

    def resolve_rgb(
        self,
        color: Color,
        *,
        default_rgb: tuple[int, int, int],
    ) -> tuple[int, int, int]:
        """Resolve *color* to 8-bit ``(r, g, b)`` using :attr:`palette_overrides`.

        Parameters
        ----------
        color : Color
            Cell foreground, background, or underline color token (``None`` for
            terminal default).
        default_rgb : tuple[int, int, int]
            Fallback ``(r, g, b)`` returned when *color* is ``None``.

        Returns
        -------
        tuple[int, int, int]
            Resolved 8-bit ``(r, g, b)`` color tuple.

        References
        ----------
        - `xterm Control Sequences — OSC 4 Palette Overrides
          <https://invisible-island.net/xterm/ctlseqs/ctlseqs.html>`__

        Examples
        --------
        >>> from libvt.style import AnsiColor, Appearance
        >>> app = Appearance(palette_overrides=((1, (220, 40, 40)),))
        >>> app.resolve_rgb(AnsiColor.RED, default_rgb=(255, 255, 255))
        (220, 40, 40)
        >>> app.resolve_rgb(None, default_rgb=(10, 20, 30))
        (10, 20, 30)
        """
        if color is None:
            return default_rgb
        if isinstance(color, RgbColor):
            return (color.r, color.g, color.b)
        idx = int(color) if isinstance(color, AnsiColor) else color.index
        for ov_idx, ov_rgb in self.palette_overrides:
            if ov_idx == idx:
                return ov_rgb
        return _resolve_color_rgb(color, default_rgb)


DEFAULT_APPEARANCE: Appearance = Appearance()


__all__ = [
    "DEFAULT_APPEARANCE",
    "DEFAULT_STYLE",
    "AnsiColor",
    "Appearance",
    "Color",
    "Hyperlink",
    "IndexedColor",
    "RgbColor",
    "Style",
    "UnderlineStyle",
]
