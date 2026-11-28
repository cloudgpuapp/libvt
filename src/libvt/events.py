"""Open nominal ``Event`` hierarchy and structured terminal notification records."""

from __future__ import annotations

import collections.abc
import enum
import types
import typing as t
from dataclasses import dataclass

if t.TYPE_CHECKING:
    from libvt.config import ColorScheme
    from libvt.status import ProgramStatus


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class Event:
    """Open nominal base class for structured terminal events.

    Built-in and integration-defined event records inherit from :class:`Event`
    with keyword-only fields so new attributes can be added with defaults
    without breaking callers or ``match`` class patterns. Use
    :type:`KnownEvent` when static exhaustiveness over built-in core events is
    desired.

    Examples
    --------
    >>> from dataclasses import dataclass
    >>> from libvt.events import Bell, Event
    >>> isinstance(Bell(), Event)
    True
    >>> @dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
    ... class CustomMuxEvent(Event):
    ...     pane: str
    >>> issubclass(CustomMuxEvent, Event)
    True
    """


class TitleTarget(enum.StrEnum):
    """Target surface updated by a :class:`TitleChanged` notification."""

    WINDOW = "window"
    ICON = "icon"
    BOTH = "both"
    TMUX_WINDOW_NAME = "tmux_window_name"


class CwdSource(enum.StrEnum):
    """Escape sequence family that reported a working-directory update."""

    OSC_7 = "osc_7"
    OSC_9_9 = "osc_9_9"
    OSC_633_P = "osc_633_p"


class PromptKind(enum.StrEnum):
    """``OSC 133`` / ``OSC 633`` semantic-shell prompt zone markers."""

    PROMPT_START = "A"
    COMMAND_START = "B"
    COMMAND_EXECUTED = "C"
    COMMAND_FINISHED = "D"


@dataclass(frozen=True, slots=True)
class PromptZone:
    """Semantic shell prompt boundary emitted via ``OSC 133`` or ``OSC 633``.

    Attributes
    ----------
    kind : PromptKind
        Marker kind (``A``, ``B``, ``C``, or ``D``).
    abs_row : int
        Monotonic row index from the top of primary scroll history so scrolling
        never invalidates stored coordinates.
    col : int
        Zero-based column index when the marker arrived.
    exit_code : int | None
        Parsed exit status on ``D`` markers when supplied, else ``None``.
    """

    kind: PromptKind
    abs_row: int
    col: int
    exit_code: int | None = None


class EraseCause(enum.StrEnum):
    """Reason a screen rectangle was cleared or scrolled."""

    ED = "ed"
    EL = "el"
    ECH = "ech"
    DECSED = "decsed"
    DECSEL = "decsel"
    SCROLL = "scroll"
    RESET = "reset"


@dataclass(frozen=True, slots=True)
class Rect:
    """Zero-based rectangular cell region.

    Attributes
    ----------
    row : int
        Top row index (``0``-based).
    col : int
        Left column index (``0``-based).
    rows : int
        Height in rows.
    cols : int
        Width in columns.
    """

    row: int
    col: int
    rows: int
    cols: int


@dataclass(frozen=True, slots=True)
class SixelData:
    """Zero-dependency ``DCS ... q`` SIXEL payload record.

    Attributes
    ----------
    row : int
        Zero-based cursor row at SIXEL entry.
    col : int
        Zero-based cursor column at SIXEL entry.
    params : tuple[int, ...]
        Parsed ``DCS`` numeric header parameters.
    payload : bytes
        Raw SIXEL data bytes up to ``ST``.
    """

    row: int
    col: int
    params: tuple[int, ...]
    payload: bytes


@dataclass(frozen=True, slots=True)
class KittyCommand:
    """Zero-dependency ``APC G`` Kitty graphics protocol record.

    Attributes
    ----------
    row : int
        Zero-based cursor row when the command arrived.
    col : int
        Zero-based cursor column when the command arrived.
    control : collections.abc.Mapping[str, str]
        Immutable key-value control header pairs before ``;``.
    payload : bytes
        Encoded payload bytes following ``;``.
    """

    row: int
    col: int
    control: collections.abc.Mapping[str, str]
    payload: bytes

    def __post_init__(self) -> None:
        """Freeze ``control`` inside a :class:`types.MappingProxyType`."""
        if not isinstance(self.control, types.MappingProxyType):
            object.__setattr__(
                self, "control", types.MappingProxyType(dict(self.control))
            )


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class Bell(Event):
    """Emitted when ``BEL`` (``0x07``) executes in ``GROUND``."""


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class TitleChanged(Event):
    r"""Emitted when ``OSC 0``/``1``/``2``, ``CSI 23 t``, or ``ESC k`` sets a title.

    Attributes
    ----------
    title : str
        Updated title or window-name string.
    target : TitleTarget
        Title surface updated (``BOTH`` for ``OSC 0``, ``ICON`` for ``OSC 1``,
        ``WINDOW`` for ``OSC 2`` / ``CSI 23 t``, or ``TMUX_WINDOW_NAME`` for
        ``ESC k ... ST``).
    """

    title: str
    target: TitleTarget = TitleTarget.BOTH


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class WorkingDirectoryChanged(Event):
    """Emitted when ``OSC 7``, ``OSC 9;9``, or ``OSC 633;P;Cwd=`` updates CWD.

    Attributes
    ----------
    uri : str
        Reported ``file://`` URI or raw directory string.
    path : str
        Decoded path component extracted from ``uri``.
    source : CwdSource
        Sequence family that reported the working directory.
    """

    uri: str
    path: str
    source: CwdSource = CwdSource.OSC_7


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class ClipboardWrite(Event):
    """Emitted when ``OSC 52`` writes base64-decoded text to a selection target.

    Attributes
    ----------
    selection : str
        Clipboard selection targets (e.g. ``"c"`` or ``"p"``).
    text : str
        Decoded UTF-8 text written by the application.
    """

    selection: str
    text: str


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class ClipboardReadRequested(Event):
    r"""Emitted when ``OSC 52 ; <selection> ; ?`` queries clipboard contents.

    Emitted only when :attr:`~libvt.config.Policy.clipboard_read` is
    :attr:`~libvt.config.ClipboardReadPolicy.EMIT_EVENT`; ``libvt`` never
    synthesizes clipboard reply bytes automatically.

    Attributes
    ----------
    selection : str
        Requested clipboard selection target(s) (e.g. ``"c"`` or ``"p"``).

    References
    ----------
    - `xterm Control Sequences — Manipulate Selection Data (OSC 52)
      <https://invisible-island.net/xterm/ctlseqs/ctlseqs.html>`__
    - `ghostty-org/ghostty clipboard_operation.zig (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/osc/parsers/clipboard_operation.zig#L24-L45>`__
    - `tmux/tmux input.c (3.8)
      <https://github.com/tmux/tmux/blob/3.8/input.c#L3395-L3398>`__

    Examples
    --------
    >>> from libvt.config import ClipboardReadPolicy, Policy
    >>> from libvt.terminal import Terminal
    >>> term = Terminal(
    ...     policy=Policy(clipboard_read=ClipboardReadPolicy.EMIT_EVENT),
    ...     record_events=True,
    ... )
    >>> term.feed(b"\x1b]52;c;?\x07")
    >>> term.drain_events()
    (ClipboardReadRequested(selection='c'),)
    """

    selection: str


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class PromptMark(Event):
    """Emitted when ``OSC 133`` or ``OSC 633`` records a semantic prompt zone.

    Attributes
    ----------
    zone : PromptZone
        Recorded prompt zone descriptor.
    """

    zone: PromptZone


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class ShellCommandReported(Event):
    r"""Emitted when ``OSC 633 ; E`` reports an executed shell command line.

    Attributes
    ----------
    command : str
        Unescaped command string reported by shell integration.
    nonce : str | None
        Optional verification nonce following the command field, else ``None``.

    References
    ----------
    - `VS Code Terminal Shell Integration (OSC 633;E)
      <https://code.visualstudio.com/docs/terminal/shell-integration>`__
    - `microsoft/vscode osc633Parser.ts (1.148.0)
      <https://github.com/microsoft/vscode/blob/1.148.0/src/vs/platform/agentHost/node/osc633Parser.ts#L48-L52>`__

    Examples
    --------
    >>> from libvt.terminal import Terminal
    >>> term = Terminal(rows=2, cols=20, record_events=True)
    >>> term.feed(b"\x1b]633;E;echo\\x20hi;nonce-1\x07")
    >>> term.drain_events()
    (ShellCommandReported(command='echo hi', nonce='nonce-1'),)
    """

    command: str
    nonce: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class ShellPropertyChanged(Event):
    r"""Emitted when ``OSC 633 ; P`` sets a non-``Cwd`` shell property.

    Attributes
    ----------
    name : str
        Property key before ``=``.
    value : str
        Unescaped property value after ``=``.

    References
    ----------
    - `VS Code Terminal Shell Integration (OSC 633;P)
      <https://code.visualstudio.com/docs/terminal/shell-integration>`__
    - `microsoft/vscode shellIntegrationAddon.ts (1.148.0)
      <https://github.com/microsoft/vscode/blob/1.148.0/src/vs/platform/terminal/common/xterm/shellIntegrationAddon.ts#L571-L582>`__

    Examples
    --------
    >>> from libvt.terminal import Terminal
    >>> term = Terminal(rows=2, cols=20, record_events=True)
    >>> term.feed(b"\x1b]633;P;HasRichCommandDetection=True\x07")
    >>> term.drain_events()
    (ShellPropertyChanged(name='HasRichCommandDetection', value='True'),)
    """

    name: str
    value: str


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class ProgramStatusChanged(Event):
    """Emitted when ``OSC 7501`` or ``OSC 9;4`` mutates task status.

    Attributes
    ----------
    status : ProgramStatus | None
        Updated task record, or ``None`` when all records were cleared.
    task_id : str
        Task identifier affected by the update (``""`` for root).
    """

    status: ProgramStatus | None
    task_id: str = ""


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class RenderHoldChanged(Event):
    """Emitted when DEC mode ``?2026`` synchronized output starts or ends.

    Attributes
    ----------
    active : bool
        ``True`` on ``?2026h`` start; ``False`` on ``?2026l`` commit or expiry.
    sync_generation : int
        Monotonic synchronized-update batch counter.
    expired : bool
        ``True`` when ended by
        :meth:`~libvt.terminal.Terminal.expire_synchronized_output`.
    """

    active: bool
    sync_generation: int
    expired: bool = False


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class ColorSchemeQueried(Event):
    """Emitted when ``CSI ? 996 n`` queries the host color scheme.

    Attributes
    ----------
    scheme : ColorScheme
        Scheme reported back to the application.
    """

    scheme: ColorScheme


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class InBandResize(Event):
    """Emitted when ``resize()`` queues a ``?2048`` in-band resize report.

    Attributes
    ----------
    rows : int
        New terminal height in rows.
    cols : int
        New terminal width in columns.
    """

    rows: int
    cols: int


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class SixelGraphic(Event):
    """Emitted when a ``DCS ... q`` SIXEL graphic sequence completes.

    Attributes
    ----------
    data : SixelData
        Captured SIXEL header and payload.
    """

    data: SixelData


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class KittyGraphic(Event):
    """Emitted when an ``APC G`` Kitty graphics sequence completes.

    Attributes
    ----------
    command : KittyCommand
        Captured Kitty control dictionary and payload.
    """

    command: KittyCommand


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class ScreenErased(Event):
    """Emitted when cells clear or scroll on the active screen.

    Attributes
    ----------
    rect : Rect
        Zero-based rectangle affected.
    cause : EraseCause
        Operation that cleared or scrolled the region.
    active_is_alt : bool
        ``True`` when the erase occurred on the ``?1049`` alternate screen.
    """

    rect: Rect
    cause: EraseCause
    active_is_alt: bool


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class Passthrough(Event):
    """Emitted when a ``DCS tmux; ESC ESC ... ST`` passthrough envelope arrives.

    Attributes
    ----------
    data : bytes
        Payload bytes with one layer of ``ESC ESC`` un-doubled.
    """

    data: bytes


class NotificationSource(enum.StrEnum):
    """Protocol origin of a :class:`Notification` event.

    References
    ----------
    - `Kitty Desktop Notification Protocol (OSC 99)
      <https://sw.kovidgoyal.net/kitty/desktop-notifications/>`__

    Examples
    --------
    >>> from libvt.events import NotificationSource
    >>> NotificationSource.OSC_99.value
    'osc_99'
    """

    OSC_9 = "osc_9"
    OSC_99 = "osc_99"
    OSC_777 = "osc_777"


class NotificationUrgency(enum.StrEnum):
    """Desktop notification urgency level (Kitty ``OSC 99`` ``u=0/1/2``).

    References
    ----------
    - `Kitty Desktop Notification Protocol (OSC 99) — Urgency
      <https://sw.kovidgoyal.net/kitty/desktop-notifications/#urgency>`__

    Examples
    --------
    >>> from libvt.events import NotificationUrgency
    >>> NotificationUrgency.HIGH.value
    'high'
    """

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class Notification(Event):
    r"""Emitted when ``OSC 9``, Kitty ``OSC 99``, or ``OSC 777`` notifies.

    Attributes
    ----------
    source : NotificationSource
        Originating escape protocol (``OSC_9``, ``OSC_99``, or ``OSC_777``).
    title : str
        Sanitized notification title (``""`` for ``OSC 9`` body-only messages).
    body : str
        Sanitized notification body text.
    notification_id : str
        Optional notification identifier from Kitty ``OSC 99`` ``i=`` metadata.
    urgency : NotificationUrgency
        Urgency level (``LOW``, ``NORMAL``, or ``HIGH``; defaults to ``NORMAL``).

    References
    ----------
    - `Kitty Desktop Notification Protocol (OSC 99)
      <https://sw.kovidgoyal.net/kitty/desktop-notifications/>`__
    - `ghostty-org/ghostty kitty_desktop_notification.zig (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/osc/parsers/kitty_desktop_notification.zig#L101-L218>`__
    - `ghostty-org/ghostty rxvt_extension.zig (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/osc/parsers/rxvt_extension.zig#L8-L45>`__

    Examples
    --------
    >>> from libvt.terminal import Terminal
    >>> term = Terminal(record_events=True)
    >>> term.feed(b"\x1b]777;notify;Build;All green\x07")
    >>> ev = term.drain_events()[0]
    >>> (ev.source.value, ev.title, ev.body)
    ('osc_777', 'Build', 'All green')
    """

    source: NotificationSource
    title: str = ""
    body: str = ""
    notification_id: str = ""
    urgency: NotificationUrgency = NotificationUrgency.NORMAL


@dataclass(frozen=True, slots=True, kw_only=True, match_args=False)
class UnhandledSequence(Event):
    """Recorded when an unrecognized control sequence arrives and ``strict=False``.

    Attributes
    ----------
    kind : str
        Sequence family (``"esc"``, ``"csi"``, ``"osc"``, ``"dcs"``, or ``"apc"``).
    summary : str
        Sanitized compact representation of the unrecognized sequence.
    """

    kind: str
    summary: str


type KnownEvent = (
    Bell
    | TitleChanged
    | WorkingDirectoryChanged
    | ClipboardWrite
    | ClipboardReadRequested
    | PromptMark
    | ShellCommandReported
    | ShellPropertyChanged
    | ProgramStatusChanged
    | RenderHoldChanged
    | ColorSchemeQueried
    | InBandResize
    | SixelGraphic
    | KittyGraphic
    | ScreenErased
    | Passthrough
    | Notification
    | UnhandledSequence
)

__all__ = [
    "Bell",
    "ClipboardReadRequested",
    "ClipboardWrite",
    "ColorSchemeQueried",
    "CwdSource",
    "EraseCause",
    "Event",
    "InBandResize",
    "KittyCommand",
    "KittyGraphic",
    "KnownEvent",
    "Notification",
    "NotificationSource",
    "NotificationUrgency",
    "Passthrough",
    "ProgramStatusChanged",
    "PromptKind",
    "PromptMark",
    "PromptZone",
    "Rect",
    "RenderHoldChanged",
    "ScreenErased",
    "ShellCommandReported",
    "ShellPropertyChanged",
    "SixelData",
    "SixelGraphic",
    "TitleChanged",
    "TitleTarget",
    "UnhandledSequence",
    "WorkingDirectoryChanged",
]
