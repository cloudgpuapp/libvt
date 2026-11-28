"""Mode-aware input event types, Kitty keyboard flag stacks, and paste guards."""

from __future__ import annotations

import enum
from dataclasses import dataclass

from libvt.exc import UnsafePasteError
from libvt.modes import Mode, ModeState


class KeyMod(enum.IntFlag):
    """Keyboard and mouse modifier bitmask matching Kitty ``CSI u`` bits."""

    NONE = 0
    SHIFT = 1
    ALT = 2
    CTRL = 4
    SUPER = 8
    HYPER = 16
    META = 32


class KeyAction(enum.IntEnum):
    """Key press lifecycle event type for Kitty ``CSI u``."""

    PRESS = 1
    REPEAT = 2
    RELEASE = 3


class KittyKeyboardFlags(enum.IntFlag):
    """Progressive-enhancement flags for the Kitty Keyboard Protocol (``CSI u``)."""

    NONE = 0
    DISAMBIGUATE = 1
    REPORT_EVENT_TYPES = 2
    REPORT_ALTERNATE_KEYS = 4
    REPORT_ALL_KEYS = 8
    REPORT_ASSOCIATED_TEXT = 16


class KittyKeyboardStack:
    """Bounded per-screen stack of :class:`KittyKeyboardFlags`."""

    __slots__ = ("_max_depth", "_stack")

    def __init__(self, *, max_depth: int = 8) -> None:
        self._max_depth = max_depth
        self._stack: list[int] = [0]

    @property
    def flags(self) -> KittyKeyboardFlags:
        """Return currently active :class:`KittyKeyboardFlags`."""
        return KittyKeyboardFlags(self._stack[-1] if self._stack else 0)

    def push(self, flags: int) -> None:
        """Push *flags* onto the stack (``CSI > flags u``), evicting oldest on full."""
        masked = flags & 0x1F
        if len(self._stack) >= self._max_depth:
            self._stack.pop(0)
        self._stack.append(masked)

    def pop(self, count: int = 1) -> None:
        """Pop *count* entries (``CSI < count u``), keeping ``0`` when emptied."""
        n = max(1, count)
        if n >= len(self._stack):
            self._stack = [0]
        else:
            del self._stack[-n:]

    def set_flags(self, flags: int, mode: int = 1) -> None:
        """Update top-of-stack flags via ``CSI = flags ; mode u``."""
        masked = flags & 0x1F
        cur = self._stack[-1] if self._stack else 0
        if mode == 1:
            self._stack[-1] = masked
        elif mode == 2:
            self._stack[-1] = cur | masked
        elif mode == 3:
            self._stack[-1] = cur & ~masked

    def reset(self) -> None:
        """Reset keyboard flags to legacy mode ``0``."""
        self._stack = [0]


_MOD_NAMES: dict[str, KeyMod] = {
    "shift": KeyMod.SHIFT,
    "alt": KeyMod.ALT,
    "opt": KeyMod.ALT,
    "option": KeyMod.ALT,
    "ctrl": KeyMod.CTRL,
    "control": KeyMod.CTRL,
    "super": KeyMod.SUPER,
    "cmd": KeyMod.SUPER,
    "win": KeyMod.SUPER,
    "hyper": KeyMod.HYPER,
    "meta": KeyMod.META,
}


@dataclass(frozen=True, slots=True)
class KeyEvent:
    """Structured keyboard event for outbound PTY encoding.

    Attributes
    ----------
    key : str
        Single Unicode character (e.g. ``"a"``, ``"A"``) or canonical key name
        (``"enter"``, ``"tab"``, ``"escape"``, ``"backspace"``, ``"up"``,
        ``"down"``, ``"right"``, ``"left"``, ``"home"``, ``"end"``,
        ``"page_up"``, ``"page_down"``, ``"insert"``, ``"delete"``,
        ``"f1"`` through ``"f12"``, and keypad ``"kp_0"`` through ``"kp_9"``,
        ``"kp_decimal"``, ``"kp_divide"``, ``"kp_multiply"``,
        ``"kp_subtract"``, ``"kp_add"``, ``"kp_enter"``, ``"kp_equal"``,
        ``"kp_separator"``).
    modifiers : KeyMod
        Active modifier bitmask.
    action : KeyAction
        Key action (``PRESS``, ``REPEAT``, or ``RELEASE``).
    text : str
        Optional associated text for Kitty flag ``REPORT_ASSOCIATED_TEXT``.
    """

    key: str
    modifiers: KeyMod = KeyMod.NONE
    action: KeyAction = KeyAction.PRESS
    text: str = ""

    @classmethod
    def parse(cls, chord: str, *, action: KeyAction = KeyAction.PRESS) -> KeyEvent:
        """Parse a human-readable chord such as ``"ctrl+shift+p"`` or ``"up"``."""
        if chord == "+":
            return cls(key="+", action=action)
        parts = chord.split("+")
        mods = KeyMod.NONE
        for raw_mod in parts[:-1]:
            m = _MOD_NAMES.get(raw_mod.strip().lower())
            if m is None:
                msg = f"unknown key modifier {raw_mod!r} in chord {chord!r}"
                raise ValueError(msg)
            mods |= m
        raw_key = parts[-1]
        key = raw_key if len(raw_key) == 1 else raw_key.strip().lower()
        return cls(key=key, modifiers=mods, action=action)


class MouseButton(enum.IntEnum):
    """Mouse buttons and scroll wheel directions."""

    LEFT = 0
    MIDDLE = 1
    RIGHT = 2
    NONE = 3
    WHEEL_UP = 64
    WHEEL_DOWN = 65


class MouseAction(enum.StrEnum):
    """Mouse pointer action."""

    PRESS = "press"
    RELEASE = "release"
    MOVE = "move"


@dataclass(frozen=True, slots=True)
class MouseEvent:
    """Zero-based ``(row, col)`` mouse event for outbound SGR / X10 encoding.

    Attributes
    ----------
    button : MouseButton
        Mouse button or scroll wheel.
    action : MouseAction
        Pointer action (``press``, ``release``, or ``move``).
    row : int
        Zero-based terminal row.
    col : int
        Zero-based terminal column.
    modifiers : KeyMod
        Active keyboard modifiers during the mouse event.
    pixel_x : int | None
        Explicit horizontal pixel coordinate for ``?1016`` SGR-Pixel mode
        (clamped to ``>= 0``); ``None`` derives cell-center pixels from
        ``col`` and ``cell_width_px``.
    pixel_y : int | None
        Explicit vertical pixel coordinate for ``?1016`` SGR-Pixel mode
        (clamped to ``>= 0``); ``None`` derives cell-center pixels from
        ``row`` and ``cell_height_px``.
    """

    button: MouseButton
    action: MouseAction
    row: int
    col: int
    modifiers: KeyMod = KeyMod.NONE
    pixel_x: int | None = None
    pixel_y: int | None = None


@dataclass(frozen=True, slots=True)
class FocusEvent:
    """Terminal window focus-in / focus-out event (``?1004``).

    Attributes
    ----------
    focused : bool
        ``True`` on focus gain (``ESC [ I``); ``False`` on focus loss (``ESC [ O``).
    """

    focused: bool


@dataclass(frozen=True, slots=True)
class PasteEvent:
    r"""Clipboard paste payload encoded with ``?2004`` bracketing and safety checks.

    Attributes
    ----------
    text : str
        Text to paste into the terminal.
    sanitize : bool
        When ``False`` (default), raise :exc:`~libvt.exc.UnsafePasteError` on
        disallowed control characters. When ``True``, remove disallowed
        characters.
    allow_unbracketed_newlines : bool
        Permit ``\r`` and ``\n`` when ``?2004`` bracketed paste is disabled.
    """

    text: str
    sanitize: bool = False
    allow_unbracketed_newlines: bool = False


#: Outbound input event union accepted by :func:`encode_input` and
#: :meth:`~libvt.terminal.Terminal.encode`.
type InputEvent = KeyEvent | MouseEvent | FocusEvent | PasteEvent

_ARROW_CSI: dict[str, str] = {
    "up": "A",
    "down": "B",
    "right": "C",
    "left": "D",
    "home": "H",
    "end": "F",
}

_TILDE_CSI: dict[str, int] = {
    "insert": 2,
    "delete": 3,
    "page_up": 5,
    "page_down": 6,
    "f5": 15,
    "f6": 17,
    "f7": 18,
    "f8": 19,
    "f9": 20,
    "f10": 21,
    "f11": 23,
    "f12": 24,
}

_SS3_FKEYS: dict[str, str] = {
    "f1": "P",
    "f2": "Q",
    "f3": "R",
    "f4": "S",
}

_KITTY_SPECIAL_CP: dict[str, int] = {
    "escape": 27,
    "esc": 27,
    "enter": 13,
    "return": 13,
    "tab": 9,
    "backspace": 127,
}

# (numeric_text, ss3_final, kitty_functional_cp)
_KEYPAD_MAP: dict[str, tuple[str, str, int]] = {
    "kp_0": ("0", "p", 57399),
    "kp_1": ("1", "q", 57400),
    "kp_2": ("2", "r", 57401),
    "kp_3": ("3", "s", 57402),
    "kp_4": ("4", "t", 57403),
    "kp_5": ("5", "u", 57404),
    "kp_6": ("6", "v", 57405),
    "kp_7": ("7", "w", 57406),
    "kp_8": ("8", "x", 57407),
    "kp_9": ("9", "y", 57408),
    "kp_decimal": (".", "n", 57409),
    "kp_divide": ("/", "o", 57410),
    "kp_multiply": ("*", "j", 57411),
    "kp_subtract": ("-", "m", 57412),
    "kp_add": ("+", "k", 57413),
    "kp_enter": ("\r", "M", 57414),
    "kp_equal": ("=", "X", 57415),
    "kp_separator": (",", "l", 57416),
}


class MouseTracker:
    """Session-scoped mouse drag cell filter for DEC mode ``?1002``.

    Tracks the most recently reported button-drag ``(row, col)`` cell on an
    interactive session so repeated ``MOVE`` events within the same character
    cell are suppressed while keeping :meth:`~libvt.terminal.Terminal.encode`
    stateless.

    References
    ----------
    - `xterm Control Sequences — Button-Event Tracking (?1002)
      <https://invisible-island.net/xterm/ctlseqs/ctlseqs.html>`__
    - `ghostty-org/ghostty src/terminal/modes.zig (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/modes.zig#L385-L393>`__
    - `tmux/tmux input.c (3.8)
      <https://github.com/tmux/tmux/blob/3.8/input.c#L1956-L1970>`__

    Examples
    --------
    >>> from libvt.input import MouseAction, MouseButton, MouseEvent, MouseTracker
    >>> from libvt.modes import Mode, ModeState
    >>> modes = ModeState()
    >>> modes.set_mode(Mode.MOUSE_BUTTON_EVENT, enabled=True)
    >>> tracker = MouseTracker()
    >>> tracker.filter_event(
    ...     MouseEvent(MouseButton.LEFT, MouseAction.PRESS, 1, 2),
    ...     modes=modes,
    ... ) is not None
    True
    >>> tracker.filter_event(
    ...     MouseEvent(MouseButton.LEFT, MouseAction.MOVE, 1, 2),
    ...     modes=modes,
    ... ) is None
    True
    """

    __slots__ = ("_last_motion_state",)

    def __init__(self) -> None:
        """Initialize an empty drag-motion tracker with no prior cell recorded.

        Examples
        --------
        >>> from libvt.input import MouseTracker
        >>> MouseTracker() is not None
        True
        """
        self._last_motion_state: tuple[tuple[int, int], MouseButton, KeyMod] | None = (
            None
        )

    def reset(self) -> None:
        """Clear remembered drag-motion cell coordinates.

        Examples
        --------
        >>> from libvt.input import MouseAction, MouseButton, MouseEvent, MouseTracker
        >>> from libvt.modes import Mode, ModeState
        >>> modes = ModeState()
        >>> modes.set_mode(Mode.MOUSE_BUTTON_EVENT, enabled=True)
        >>> tracker = MouseTracker()
        >>> _ = tracker.filter_event(
        ...     MouseEvent(MouseButton.LEFT, MouseAction.PRESS, 3, 4),
        ...     modes=modes,
        ... )
        >>> tracker.reset()
        >>> tracker.filter_event(
        ...     MouseEvent(MouseButton.LEFT, MouseAction.MOVE, 3, 4),
        ...     modes=modes,
        ... ) is not None
        True
        """
        self._last_motion_state = None

    def filter_event(
        self,
        event: MouseEvent,
        *,
        modes: ModeState,
    ) -> MouseEvent | None:
        """Return *event* to encode, or ``None`` when ``?1002`` deduplicates it.

        Under ``?1002`` (:attr:`~libvt.modes.Mode.MOUSE_BUTTON_EVENT`) without
        ``?1003`` (:attr:`~libvt.modes.Mode.MOUSE_ANY_EVENT`) or ``?1016``
        pixel motion, repeated ``MOVE`` events inside the last reported
        ``((row, col), button, modifiers)`` tuple are suppressed; ``PRESS`` and
        ``RELEASE`` always pass through.

        Parameters
        ----------
        event : MouseEvent
            Candidate mouse pointer event with zero-based ``(row, col)``.
        modes : ModeState
            Active terminal mode flags consulted for ``?1002`` / ``?1003`` /
            ``?1016``.

        Returns
        -------
        MouseEvent | None
            *event* when outbound reporting should proceed, or ``None`` when
            suppressed as a duplicate same-cell drag motion.

        References
        ----------
        - `xterm Control Sequences — Button-Event Tracking (?1002)
          <https://invisible-island.net/xterm/ctlseqs/ctlseqs.html>`__
        - `ghostty-org/ghostty src/terminal/modes.zig (v1.4.0)
          <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/modes.zig#L385-L393>`__

        Examples
        --------
        >>> from libvt.input import MouseAction, MouseButton, MouseEvent, MouseTracker
        >>> from libvt.modes import Mode, ModeState
        >>> modes = ModeState()
        >>> modes.set_mode(Mode.MOUSE_BUTTON_EVENT, enabled=True)
        >>> tracker = MouseTracker()
        >>> _ = tracker.filter_event(
        ...     MouseEvent(MouseButton.LEFT, MouseAction.PRESS, 0, 0),
        ...     modes=modes,
        ... )
        >>> tracker.filter_event(
        ...     MouseEvent(MouseButton.LEFT, MouseAction.MOVE, 0, 0),
        ...     modes=modes,
        ... ) is None
        True
        >>> tracker.filter_event(
        ...     MouseEvent(MouseButton.LEFT, MouseAction.MOVE, 0, 1),
        ...     modes=modes,
        ... ).col
        1
        """
        if not any(
            modes.is_set(m)
            for m in (
                Mode.MOUSE_X10,
                Mode.MOUSE_VT200,
                Mode.MOUSE_BUTTON_EVENT,
                Mode.MOUSE_ANY_EVENT,
            )
        ):
            self._last_motion_state = None
            return event
        if event.action == MouseAction.RELEASE:
            self._last_motion_state = None
            return event
        cell = (max(0, event.row), max(0, event.col))
        if event.action == MouseAction.PRESS:
            if event.button not in (
                MouseButton.NONE,
                MouseButton.WHEEL_UP,
                MouseButton.WHEEL_DOWN,
            ):
                self._last_motion_state = (cell, event.button, event.modifiers)
            return event
        if (
            modes.is_set(Mode.MOUSE_BUTTON_EVENT)
            and not modes.is_set(Mode.MOUSE_ANY_EVENT)
            and not modes.is_set(Mode.MOUSE_SGR_PIXELS)
            and event.button != MouseButton.NONE
        ):
            state = (cell, event.button, event.modifiers)
            if self._last_motion_state == state:
                return None
            self._last_motion_state = state
        else:
            self._last_motion_state = None
        return event


def is_safe_paste(text: str, *, bracketed: bool = True) -> bool:
    """Return ``True`` when *text* contains no escape or injection control bytes."""
    for ch in text:
        cp = ord(ch)
        if cp == 0x1B or cp == 0x7F or 0x80 <= cp <= 0x9F or cp == 0:
            return False
        if cp < 0x20:
            if ch == "\t":
                continue
            if bracketed and ch in ("\n", "\r"):
                continue
            return False
    return True


def encode_paste(
    text: str,
    *,
    bracketed: bool,
    sanitize: bool = False,
    allow_unbracketed_newlines: bool = False,
) -> bytes:
    r"""Encode *text* for terminal paste, wrapping with ``?2004`` when *bracketed*.

    By default, rejects ``ESC``, ``NUL``, ``DEL``, 8-bit ``C1`` controls, and
    ``C0`` controls other than ``\t`` (and ``\n`` / ``\r`` when *bracketed* or
    *allow_unbracketed_newlines* is ``True``) with
    :exc:`~libvt.exc.UnsafePasteError`. Pass ``sanitize=True`` to remove
    disallowed characters instead.
    """
    if sanitize:
        cleaned: list[str] = []
        for ch in text:
            cp = ord(ch)
            if cp == 0x1B or cp == 0x7F or 0x80 <= cp <= 0x9F or cp == 0:
                continue
            if cp < 0x20:
                if ch == "\t" or (
                    (bracketed or allow_unbracketed_newlines) and ch in ("\n", "\r")
                ):
                    cleaned.append(ch)
                continue
            cleaned.append(ch)
        payload = "".join(cleaned).encode("utf-8")
    else:
        for ch in text:
            cp = ord(ch)
            if cp == 0x1B or cp == 0x7F or 0x80 <= cp <= 0x9F or cp == 0:
                msg = f"paste contains unsafe control/escape codepoint U+{cp:04X}"
                raise UnsafePasteError(msg)
            if cp < 0x20:
                if ch == "\t":
                    continue
                if (bracketed or allow_unbracketed_newlines) and ch in ("\n", "\r"):
                    continue
                msg = (
                    f"paste contains newline/control U+{cp:04X} while bracketed "
                    f"paste (?2004) is {'enabled' if bracketed else 'disabled'}"
                )
                raise UnsafePasteError(msg)
        payload = text.encode("utf-8")

    if bracketed:
        return b"\x1b[200~" + payload + b"\x1b[201~"
    return payload


def _is_ascii_alpha(k: str) -> bool:
    return "a" <= k <= "z" or "A" <= k <= "Z"


def _has_legacy_c0_mapping(k: str) -> bool:
    return _is_ascii_alpha(k) or k in (" ", "@", "[", "\\", "]", "^", "_", "/")


def _encode_key(
    event: KeyEvent,
    *,
    modes: ModeState,
    kitty_flags: KittyKeyboardFlags,
    modify_other_keys: int = 0,
) -> bytes:
    r"""Encode a keyboard *event* respecting DEC modes, ``XTMODKEYS``, and ``CSI u``.

    Honors ``?8`` (``DECARM`` auto-repeat suppression outside Kitty
    ``REPORT_EVENT_TYPES``), ``?66`` (``DECNKM`` application keypad ``SS3``
    encoding), and ``?67`` (``DECBKM`` backarrow ``0x08`` vs ``0x7F``).

    References
    ----------
    - `DEC VT330/VT340 Programmer Reference Manual — DECBKM (?67)
      <https://vt100.net/dec/ek-vt3xx-tp-002.pdf>`__
    - `Kitty Keyboard Protocol Specification
      <https://sw.kovidgoyal.net/kitty/keyboard-protocol/>`__
    - `ghostty-org/ghostty src/terminal/modes.zig (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/modes.zig#L371-L383>`__

    Examples
    --------
    >>> from libvt.input import KeyAction, KeyEvent, KittyKeyboardFlags, _encode_key
    >>> from libvt.modes import Mode, ModeState
    >>> modes = ModeState()
    >>> modes.set_mode(Mode.AUTO_REPEAT, enabled=False)
    >>> _encode_key(
    ...     KeyEvent("a", action=KeyAction.REPEAT),
    ...     modes=modes,
    ...     kitty_flags=KittyKeyboardFlags.NONE,
    ... )
    b''
    >>> modes.set_mode(Mode.APPLICATION_KEYPAD, enabled=True)
    >>> _encode_key(
    ...     KeyEvent("kp_enter"),
    ...     modes=modes,
    ...     kitty_flags=KittyKeyboardFlags.NONE,
    ... )
    b'\x1bOM'
    """
    report_events = bool(kitty_flags & KittyKeyboardFlags.REPORT_EVENT_TYPES)
    if event.action == KeyAction.RELEASE and not report_events:
        return b""
    if (
        event.action == KeyAction.REPEAT
        and not report_events
        and not modes.is_set(Mode.AUTO_REPEAT)
    ):
        return b""

    mod_param = int(event.modifiers) + 1
    ev_suffix = (
        f":{int(event.action)}"
        if report_events and event.action != KeyAction.PRESS
        else ""
    )

    k = event.key
    k_low = k if len(k) == 1 else k.lower()

    # Functional arrows / Home / End
    if k_low in _ARROW_CSI:
        final = _ARROW_CSI[k_low]
        if mod_param == 1 and not ev_suffix:
            if modes.is_set(Mode.DECCKM):
                return f"\x1bO{final}".encode("ascii")
            return f"\x1b[{final}".encode("ascii")
        return f"\x1b[1;{mod_param}{ev_suffix}{final}".encode("ascii")

    # SS3 F1-F4
    if k_low in _SS3_FKEYS:
        final = _SS3_FKEYS[k_low]
        if mod_param == 1 and not ev_suffix:
            return f"\x1bO{final}".encode("ascii")
        return f"\x1b[1;{mod_param}{ev_suffix}{final}".encode("ascii")

    # Tilde functional keys
    if k_low in _TILDE_CSI:
        num = _TILDE_CSI[k_low]
        if mod_param == 1 and not ev_suffix:
            return f"\x1b[{num}~".encode("ascii")
        return f"\x1b[{num};{mod_param}{ev_suffix}~".encode("ascii")

    disambig = bool(
        kitty_flags
        & (KittyKeyboardFlags.DISAMBIGUATE | KittyKeyboardFlags.REPORT_ALL_KEYS),
    )
    report_all = bool(kitty_flags & KittyKeyboardFlags.REPORT_ALL_KEYS)
    use_xtmod = kitty_flags == KittyKeyboardFlags.NONE and modify_other_keys in (1, 2)

    # Keypad keys (DECNKM ?66 / ESC = / ESC >)
    if k_low in _KEYPAD_MAP:
        num_txt, ss3_fin, kp_cp = _KEYPAD_MAP[k_low]
        if report_all or disambig or bool(ev_suffix):
            if mod_param == 1 and not ev_suffix:
                return f"\x1b[{kp_cp}u".encode("ascii")
            return f"\x1b[{kp_cp};{mod_param}{ev_suffix}u".encode("ascii")
        if modes.is_set(Mode.APPLICATION_KEYPAD):
            if mod_param == 1:
                return f"\x1bO{ss3_fin}".encode("ascii")
            return f"\x1bO{mod_param}{ss3_fin}".encode("ascii")
        raw_kp = num_txt.encode("ascii")
        return (b"\x1b" + raw_kp) if (event.modifiers & KeyMod.ALT) else raw_kp

    # Named C0 keys (escape, enter, tab, backspace)
    if k_low in _KITTY_SPECIAL_CP:
        cp = _KITTY_SPECIAL_CP[k_low]
        if (
            event.action == KeyAction.RELEASE
            and not report_all
            and k_low not in ("escape", "esc")
            and event.modifiers == KeyMod.NONE
        ):
            return b""
        if (
            report_all
            or bool(ev_suffix)
            or (
                disambig
                and (k_low in ("escape", "esc") or event.modifiers != KeyMod.NONE)
            )
        ):
            if mod_param == 1 and not ev_suffix:
                return f"\x1b[{cp}u".encode("ascii")
            return f"\x1b[{cp};{mod_param}{ev_suffix}u".encode("ascii")
        decbkm = modes.is_set(Mode.BACKARROW_IS_BS)
        legacy_cp = (0x08 if decbkm else 0x7F) if k_low == "backspace" else cp
        if (
            use_xtmod
            and event.modifiers != KeyMod.NONE
            and (
                modify_other_keys == 2
                or not (
                    (k_low == "tab" and event.modifiers == KeyMod.SHIFT)
                    or event.modifiers == KeyMod.ALT
                    or (k_low == "backspace" and bool(event.modifiers & KeyMod.CTRL))
                )
            )
        ):
            return f"\x1b[27;{mod_param};{legacy_cp}~".encode("ascii")
        if k_low == "tab" and (event.modifiers & KeyMod.SHIFT):
            return b"\x1b[Z"
        if k_low == "backspace" and (event.modifiers & KeyMod.CTRL):
            legacy_cp = 0x7F if decbkm else 0x08
        raw = bytes([legacy_cp])
        return (b"\x1b" + raw) if (event.modifiers & KeyMod.ALT) else raw

    if len(k) != 1:
        msg = f"unsupported key identifier {k!r}"
        raise ValueError(msg)

    cp = ord(k)
    if (
        report_all
        or bool(ev_suffix)
        or (disambig and (event.modifiers & ~KeyMod.SHIFT) != KeyMod.NONE)
    ):
        base_cp = ord(k.lower()) if "A" <= k <= "Z" else cp
        mods = event.modifiers | (KeyMod.SHIFT if "A" <= k <= "Z" else KeyMod.NONE)
        mp = int(mods) + 1
        if mp == 1 and not ev_suffix:
            return f"\x1b[{base_cp}u".encode("ascii")
        return f"\x1b[{base_cp};{mp}{ev_suffix}u".encode("ascii")

    if use_xtmod and event.modifiers != KeyMod.NONE:
        mods = event.modifiers | (KeyMod.SHIFT if "A" <= k <= "Z" else KeyMod.NONE)
        cp_out = ord(k.upper()) if ("a" <= k <= "z" and (mods & KeyMod.SHIFT)) else cp
        if mods == KeyMod.SHIFT:
            if cp_out == 0x20:
                return b"\x1b[27;2;32~"
            if modify_other_keys == 2 and 0x40 <= cp_out <= 0x7F:
                return f"\x1b[27;2;{cp_out}~".encode("ascii")
        else:
            if modify_other_keys == 2:
                return f"\x1b[27;{int(mods) + 1};{cp_out}~".encode("ascii")
            legacy_ctrl = mods in (KeyMod.CTRL, KeyMod.CTRL | KeyMod.ALT) and (
                _has_legacy_c0_mapping(k)
            )
            legacy_alt = (mods & ~(KeyMod.ALT | KeyMod.SHIFT)) == KeyMod.NONE and bool(
                mods & KeyMod.ALT
            )
            if not (legacy_ctrl or legacy_alt):
                return f"\x1b[27;{int(mods) + 1};{cp_out}~".encode("ascii")

    # Legacy xterm key encoding
    out_char = (
        k.upper() if ("a" <= k <= "z" and (event.modifiers & KeyMod.SHIFT)) else k
    )
    if event.modifiers & KeyMod.CTRL:
        if _is_ascii_alpha(k):
            raw = bytes([(ord(k) | 0x20) - 0x60])
        elif k in (" ", "@"):
            raw = b"\x00"
        elif k == "[":
            raw = b"\x1b"
        elif k == "\\":
            raw = b"\x1c"
        elif k == "]":
            raw = b"\x1d"
        elif k == "^":
            raw = b"\x1e"
        elif k in ("_", "/"):
            raw = b"\x1f"
        else:
            raw = out_char.encode("utf-8")
    else:
        raw = out_char.encode("utf-8")

    if event.modifiers & KeyMod.ALT:
        return b"\x1b" + raw
    return raw


def _encode_mouse(
    event: MouseEvent,
    *,
    modes: ModeState,
    active_is_alt: bool | None = None,
    cell_width_px: int = 8,
    cell_height_px: int = 16,
) -> bytes:
    any_event = modes.is_set(Mode.MOUSE_ANY_EVENT)
    btn_event = modes.is_set(Mode.MOUSE_BUTTON_EVENT)
    vt200 = modes.is_set(Mode.MOUSE_VT200)
    x10 = modes.is_set(Mode.MOUSE_X10)

    if not (any_event or btn_event or vt200 or x10):
        eff_alt = (
            bool(
                modes.is_set(Mode.ALT_SCREEN)
                or modes.is_set(Mode.ALT_SCREEN_1047)
                or modes.is_set(Mode.ALT_SCREEN_47)
            )
            if active_is_alt is None
            else active_is_alt
        )
        if (
            eff_alt
            and modes.is_set(Mode.ALTERNATE_SCROLL)
            and event.action == MouseAction.PRESS
        ):
            if event.button == MouseButton.WHEEL_UP:
                return b"\x1bOA" if modes.is_set(Mode.DECCKM) else b"\x1b[A"
            if event.button == MouseButton.WHEEL_DOWN:
                return b"\x1bOB" if modes.is_set(Mode.DECCKM) else b"\x1b[B"
        return b""
    if (
        event.action == MouseAction.MOVE
        and not any_event
        and not (btn_event and event.button != MouseButton.NONE)
    ):
        return b""
    if (
        event.action == MouseAction.RELEASE
        and x10
        and not (vt200 or btn_event or any_event)
    ):
        return b""

    code = int(event.button)
    if event.action == MouseAction.MOVE:
        code |= 32
    if event.modifiers & KeyMod.SHIFT:
        code |= 4
    if event.modifiers & KeyMod.ALT:
        code |= 8
    if event.modifiers & KeyMod.CTRL:
        code |= 16

    if modes.is_set(Mode.MOUSE_SGR_PIXELS):
        can_encode_px = (event.pixel_x is not None or cell_width_px > 0) and (
            event.pixel_y is not None or cell_height_px > 0
        )
        if can_encode_px:
            cw = max(0, cell_width_px)
            ch = max(0, cell_height_px)
            px = (
                max(0, event.pixel_x)
                if event.pixel_x is not None
                else (max(0, event.col) * cw + cw // 2)
            )
            py = (
                max(0, event.pixel_y)
                if event.pixel_y is not None
                else (max(0, event.row) * ch + ch // 2)
            )
            final = "m" if event.action == MouseAction.RELEASE else "M"
            return f"\x1b[<{code};{px};{py}{final}".encode("ascii")

    if modes.is_set(Mode.MOUSE_SGR):
        final = "m" if event.action == MouseAction.RELEASE else "M"
        cx_sgr = max(0, event.col) + 1
        cy_sgr = max(0, event.row) + 1
        return f"\x1b[<{code};{cx_sgr};{cy_sgr}{final}".encode("ascii")

    # Classic X10 / VT200 byte-encoded coordinates (clamped to 223).
    wire_btn = 3 if event.action == MouseAction.RELEASE else code
    cx = min(255, 32 + max(0, event.col) + 1)
    cy = min(255, 32 + max(0, event.row) + 1)
    return bytes([0x1B, ord("["), ord("M"), min(255, 32 + wire_btn), cx, cy])


def encode_input(
    event: InputEvent,
    *,
    modes: ModeState,
    kitty_flags: KittyKeyboardFlags = KittyKeyboardFlags.NONE,
    modify_other_keys: int = 0,
    active_is_alt: bool | None = None,
    cell_width_px: int = 8,
    cell_height_px: int = 16,
) -> bytes:
    """Encode *event* into outbound PTY bytes respecting active terminal *modes*.

    Parameters
    ----------
    event : InputEvent
        Keyboard, mouse, focus, or paste event to encode.
    modes : ModeState
        Active ANSI and DEC private modes.
    kitty_flags : KittyKeyboardFlags
        Active Kitty ``CSI u`` progressive-enhancement flags; when non-zero,
        takes precedence over *modify_other_keys*.
    modify_other_keys : int
        ``xterm`` ``XTMODKEYS`` ``modifyOtherKeys`` level (``0``, ``1``, or
        ``2``).
    active_is_alt : bool | None
        Whether the alternate screen buffer is active for ``?1007``
        (:attr:`~libvt.modes.Mode.ALTERNATE_SCROLL`). When ``None``, inferred
        from ``?47`` / ``?1047`` / ``?1049`` in *modes*.
    cell_width_px : int
        Cell width in pixels used to derive default ``?1016`` horizontal pixel
        coordinates (falls back to ``?1006`` / X10 when ``<= 0`` and
        :attr:`MouseEvent.pixel_x` is ``None``).
    cell_height_px : int
        Cell height in pixels used to derive default ``?1016`` vertical pixel
        coordinates (falls back to ``?1006`` / X10 when ``<= 0`` and
        :attr:`MouseEvent.pixel_y` is ``None``).

    Returns
    -------
    bytes
        Encoded VT input sequence (``b""`` when suppressed by active modes).
    """
    if isinstance(event, KeyEvent):
        return _encode_key(
            event,
            modes=modes,
            kitty_flags=kitty_flags,
            modify_other_keys=modify_other_keys,
        )
    if isinstance(event, MouseEvent):
        return _encode_mouse(
            event,
            modes=modes,
            active_is_alt=active_is_alt,
            cell_width_px=cell_width_px,
            cell_height_px=cell_height_px,
        )
    if isinstance(event, FocusEvent):
        if not modes.is_set(Mode.FOCUS_EVENT):
            return b""
        return b"\x1b[I" if event.focused else b"\x1b[O"
    return encode_paste(
        event.text,
        bracketed=modes.is_set(Mode.BRACKETED_PASTE),
        sanitize=event.sanitize,
        allow_unbracketed_newlines=event.allow_unbracketed_newlines,
    )


__all__ = [
    "FocusEvent",
    "InputEvent",
    "KeyAction",
    "KeyEvent",
    "KeyMod",
    "KittyKeyboardFlags",
    "KittyKeyboardStack",
    "MouseAction",
    "MouseButton",
    "MouseEvent",
    "MouseTracker",
    "PasteEvent",
    "encode_input",
    "encode_paste",
    "is_safe_paste",
]
