"""Terminal identity profiles, security policies, and resource ceilings."""

from __future__ import annotations

import enum
import re
import typing as t
from dataclasses import dataclass

#: East Asian Ambiguous (``EA=A``) cell width setting (``1`` Western, ``2`` CJK).
type AmbiguousWidth = t.Literal[1, 2]

#: Supported ``G0``..``G3`` character-set designators (US-ASCII, DEC Special, UK).
type Charset = t.Literal["B", "0", "A"]

#: ``SIXEL`` cell-overwrite and rectangular-erase clipping policy.
type SixelErasePolicy = t.Literal["cell_mask", "whole_image"]

_TMUX_VERSION_RE = re.compile(
    r"^\s*(?:tmux\s+)?(?:next-)?([0-9]{1,3})\.([0-9]{1,3})(?:[a-z]|-rc[0-9]{0,3})?\s*\Z",
    re.ASCII,
)


def _parse_tmux_version(version: tuple[int, int] | str) -> tuple[int, int]:
    """Parse ``version`` tuple or ``tmux -V`` string into ``(major, minor)``."""
    if isinstance(version, tuple):
        if len(version) != 2 or any(
            isinstance(v, bool) or not isinstance(v, int) or not (0 <= v <= 999)
            for v in version
        ):
            msg = (
                f"invalid tmux version {repr(version)[:64]}; expected "
                "(major, minor) ints in 0..999"
            )
            raise ValueError(msg)
        return version
    if not isinstance(version, str):
        msg = f"invalid tmux version type {type(version).__name__}"
        raise TypeError(msg)
    m = _TMUX_VERSION_RE.match(version)
    if m is None:
        msg = (
            f"invalid tmux version {version[:64]!r}; expected e.g. "
            "'3.8a', 'next-3.9', or (3, 8)"
        )
        raise ValueError(msg)
    return int(m.group(1)), int(m.group(2))


class ColorScheme(enum.IntEnum):
    """``CSI ? 997 ; Ps n`` color-scheme values (``DEC ?2031`` / ``DSR ?996n``)."""

    DARK = 1
    LIGHT = 2


class RisAltScreenBehavior(enum.StrEnum):
    """How ``RIS`` (``ESC c``) handles an active ``?47``/``?1047``/``?1049`` screen."""

    EXIT_TO_PRIMARY = "exit_to_primary"
    KEEP_ACTIVE_SCREEN = "keep_active_screen"


@dataclass(frozen=True, slots=True, kw_only=True)
class Identity:
    r"""Device identification strings and ``OSC 7501`` capability advertisement.

    Attributes
    ----------
    name : str
        Human-readable profile identifier.
    da1 : bytes
        Primary Device Attributes (``CSI c``) response bytes.
    da2 : bytes
        Secondary Device Attributes (``CSI > c``) response bytes.
    xtversion : str
        Version banner emitted in ``DCS > | <xtversion> ST`` (``CSI > q``).
    osc_7501_capabilities : str
        Payload body returned for ``OSC 7501 ; ?`` queries when enabled
        (``""`` when unsupported, ``"?"`` for ``tmux``, or full capability
        list on :data:`DEFAULT_PROFILE`).

    References
    ----------
    - `ghostty-org/ghostty src/terminal/device_attributes.zig (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/device_attributes.zig#L37-L68>`__
    - `tmux/tmux input.c (3.8)
      <https://github.com/tmux/tmux/blob/3.8/input.c#L1582-L1609>`__

    Examples
    --------
    >>> from libvt.config import Identity
    >>> Identity(name="custom", xtversion="custom 1.0").xtversion
    'custom 1.0'
    """

    name: str = "libvt"
    da1: bytes = b"\x1b[?62;22c"
    da2: bytes = b"\x1b[>1;10;0c"
    xtversion: str = "libvt 0.1"
    osc_7501_capabilities: str = (
        "?:states=idle,working,done,blocked,error:kinds=permission,question,auth"
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class QueryBehavior:
    """Terminal status-request and default-color query capabilities.

    Attributes
    ----------
    decrqss_enabled : bool
        Answer ``DECRQSS`` (``DCS $ q Pt ST``) requests (default ``True``).
    xtgettcap_enabled : bool
        Answer ``XTGETTCAP`` (``DCS + q <hex> ST``) capability queries
        (default ``True``; ``False`` inside ``tmux`` panes).
    kitty_keyboard_query_enabled : bool
        Answer ``CSI ? u`` Kitty keyboard flag queries (default ``True``;
        ``False`` inside ``tmux`` panes and ``xterm``).
    color_scheme : ColorScheme
        Default scheme reported for ``CSI ? 996 n`` color-scheme queries.
    fg_rgb : tuple[int, int, int]
        Default foreground 8-bit RGB reported for ``OSC 10 ; ?``.
    bg_rgb : tuple[int, int, int]
        Default background 8-bit RGB reported for ``OSC 11 ; ?``.
    cursor_rgb : tuple[int, int, int]
        Default cursor 8-bit RGB reported for ``OSC 12 ; ?``.
    """

    decrqss_enabled: bool = True
    xtgettcap_enabled: bool = True
    kitty_keyboard_query_enabled: bool = True
    color_scheme: ColorScheme = ColorScheme.DARK
    fg_rgb: tuple[int, int, int] = (0xE5, 0xE5, 0xE5)
    bg_rgb: tuple[int, int, int] = (0x1E, 0x1E, 0x1E)
    cursor_rgb: tuple[int, int, int] = (0xE5, 0xE5, 0xE5)


@dataclass(frozen=True, slots=True, kw_only=True)
class ScreenBehavior:
    r"""Grid, margin, reset, and pixel-geometry semantics.

    Attributes
    ----------
    pending_wrap_phantom_col : bool
        When ``True``, ``pending_wrap`` treats the cursor as occupying phantom
        column ``cols`` across ``EL``/``ED``, ``ECH``/``ICH``/``DCH``, vertical
        motions, ``DECRC``, ``CPR``, and ``CUB`` / ``BS``.
    reflow_on_resize : bool
        Default reflow behavior for :meth:`~libvt.terminal.Terminal.resize`
        when ``reflow=None``.
    ed3_clears_scrollback_on_alt : bool
        When ``True``, ``CSI 3 J`` executed while the alternate screen is active
        clears primary scrollback history.
    ed2_scrolls_primary_to_history : bool
        When ``True``, primary-screen ``CSI 2 J`` (and ``CSI J`` at ``(0, 0)``)
        scrolls rows up to the last non-empty or image-bearing row into
        scrollback before clearing with ``BCE``.
    top_margin_scrolls_to_history : bool
        When ``True``, primary-screen full-width upward scrolls push
        ``DECSTBM``'s top row into scrollback even when ``top > 0``.
    hpr_vpr_enabled : bool
        When ``True``, ``HPR`` (``CSI Ps a``) and ``VPR`` (``CSI Ps e``) move
        the cursor relatively; when ``False``, both are ignored.
    il_dl_resets_col : bool
        When ``True``, ``IL`` and ``DL`` move the cursor to the active left
        margin; when ``False``, the cursor column is preserved.
    rep_wraps : bool
        When ``True``, ``REP`` (``CSI Ps b``) autowraps across the right
        margin; when ``False``, ``REP`` halts at phantom column ``cols``.
    default_g1_charset : Charset
        Initial ``G1`` character-set designation on startup and ``RIS``.
    decstr_enabled : bool
        When ``True``, ``DECSTR`` (``CSI ! p``) performs a soft terminal reset;
        when ``False``, ``CSI ! p`` is ignored.
    declrmm_enabled : bool
        When ``True``, DEC mode ``?69`` (``DECLRMM``) enables ``DECSLRM``
        horizontal margins on ``CSI Pl ; Pr s``; when ``False``, ``?69`` is
        unrecognized and ``CSI ... s`` executes ``SCOSC``.
    separate_alt_save_cursor : bool
        When ``True``, ``DECSC`` / ``SCOSC`` uses an independent cursor save
        slot rather than sharing primary-screen state with ``?1049`` (and
        ``?1048`` is unrecognized).
    ris_alt_screen : RisAltScreenBehavior
        Whether ``RIS`` (``ESC c``) exits to the primary screen
        (``EXIT_TO_PRIMARY``) or resets the active alternate screen in place
        while preserving primary history and saved cursor
        (``KEEP_ACTIVE_SCREEN``).
    allow_esc_k_title : bool
        When ``True``, ``ESC k <name> ESC \`` is consumed as a window-rename
        control string rather than printed onto the grid.
    cell_width_px : int
        Nominal cell width in pixels for ``CSI 14 t``, ``CSI 16 t``, ``?1016``,
        ``?2048``, ``TIOCSWINSZ``, and ``SIXEL`` / Kitty geometry (default ``8``).
    cell_height_px : int
        Nominal cell height in pixels for ``CSI 14 t``, ``CSI 16 t``,
        ``?1016``, ``?2048``, ``TIOCSWINSZ``, and ``SIXEL`` / Kitty geometry
        (default ``16``).
    sixel_erase_policy : SixelErasePolicy
        How text overwrites and cell erases affect ``SIXEL`` placements
        (``"cell_mask"`` or ``"whole_image"``).
    """

    pending_wrap_phantom_col: bool = False
    reflow_on_resize: bool = True
    ed3_clears_scrollback_on_alt: bool = False
    ed2_scrolls_primary_to_history: bool = False
    top_margin_scrolls_to_history: bool = False
    hpr_vpr_enabled: bool = True
    il_dl_resets_col: bool = True
    rep_wraps: bool = True
    default_g1_charset: Charset = "B"
    decstr_enabled: bool = True
    declrmm_enabled: bool = True
    separate_alt_save_cursor: bool = False
    ris_alt_screen: RisAltScreenBehavior = RisAltScreenBehavior.EXIT_TO_PRIMARY
    allow_esc_k_title: bool = False
    cell_width_px: int = 8
    cell_height_px: int = 16
    sixel_erase_policy: SixelErasePolicy = "cell_mask"


@dataclass(frozen=True, slots=True, kw_only=True)
class InputBehavior:
    """Protocol negotiation switches governing keyboard state mutations.

    Attributes
    ----------
    kitty_keyboard_enabled : bool
        Accept ``CSI > flags u``, ``CSI < n u``, and ``CSI = flags ; m u``
        Kitty keyboard stack updates (default ``True``).
    modify_other_keys_enabled : bool
        Accept ``CSI > 4 ; Pv m`` / ``CSI > 4 n`` and ``CSI ? 4 m``
        ``XTMODKEYS`` updates and queries (default ``True``).
    """

    kitty_keyboard_enabled: bool = True
    modify_other_keys_enabled: bool = True


@dataclass(frozen=True, slots=True, kw_only=True)
class UnicodeBehavior:
    """Unicode East Asian width and emoji variation-selector semantics.

    Attributes
    ----------
    ambiguous_width : AmbiguousWidth
        Rendered cell width of Unicode ``East_Asian_Width=A`` (Ambiguous)
        characters excluding ``U+FFFD`` (``1`` Western default, ``2`` CJK
        legacy width).
    vs15_narrows_wide_emoji : bool
        When ``True`` (default), ``U+FE0E`` narrows standalone wide emoji
        listed in ``emoji-variation-sequences.txt`` from ``2`` columns to ``1``.
    vs16_always_wide : bool
        When ``True``, ``U+FE0F`` widens any narrow spacing base rather than
        only ``emoji-variation-sequences.txt`` bases.
    """

    ambiguous_width: AmbiguousWidth = 1
    vs15_narrows_wide_emoji: bool = True
    vs16_always_wide: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class Profile:
    r"""Peer-neutral terminal capability profile composed of domain groups.

    Attributes
    ----------
    identity : Identity
        Device attributes, ``XTVERSION`` banner, and ``OSC 7501`` capabilities.
    queries : QueryBehavior
        Status-request switches and default RGB / color-scheme values.
    screen : ScreenBehavior
        Grid wrapping, margin, reset, ``ESC k`` rename, and pixel geometry rules.
    input : InputBehavior
        Keyboard protocol state switches (Kitty ``CSI u`` and ``XTMODKEYS``).
    unicode : UnicodeBehavior
        East Asian Ambiguous cell width and variation-selector rules.

    References
    ----------
    - `ghostty-org/ghostty src/terminal/device_attributes.zig (v1.4.0)
      <https://github.com/ghostty-org/ghostty/blob/v1.4.0/src/terminal/device_attributes.zig#L37-L68>`__
    - `tmux/tmux screen-write.c (3.8)
      <https://github.com/tmux/tmux/blob/3.8/screen-write.c#L423-L437>`__
    - `Unicode Standard Annex #11 — East Asian Width
      <https://www.unicode.org/reports/tr11/>`__

    Examples
    --------
    >>> from libvt.config import Profile, ScreenBehavior
    >>> prof = Profile(screen=ScreenBehavior(cell_width_px=10, cell_height_px=20))
    >>> (prof.screen.cell_width_px, prof.screen.cell_height_px)
    (10, 20)
    """

    identity: Identity = Identity()
    queries: QueryBehavior = QueryBehavior()
    screen: ScreenBehavior = ScreenBehavior()
    input: InputBehavior = InputBehavior()
    unicode: UnicodeBehavior = UnicodeBehavior()

    @classmethod
    def tmux(cls, version: tuple[int, int] | str = "3.8a") -> Profile:
        """Build a version-specific ``tmux`` compatibility :class:`Profile`.

        Parameters
        ----------
        version : tuple[int, int] | str
            ``tmux`` release version string (``"3.8a"``, ``"next-3.9"``) or
            ``(major, minor)`` tuple; requires ``>= (3, 3)``.

        Returns
        -------
        Profile
            Frozen pane compatibility profile matching ``tmux`` *version*.

        Raises
        ------
        ValueError
            If *version* cannot be parsed or precedes ``tmux 3.3``.

        References
        ----------
        - `tmux/tmux input.c (3.8)
          <https://github.com/tmux/tmux/blob/3.8/input.c#L1582-L1609>`__

        Examples
        --------
        >>> from libvt.config import Profile
        >>> Profile.tmux("3.8a").identity.xtversion
        'tmux 3.8'
        """
        major, minor = _parse_tmux_version(version)
        at_least_3_9 = (major, minor) >= (3, 9)
        return cls(
            identity=Identity(
                name="tmux",
                da1=b"\x1b[?1;2c",
                da2=b"\x1b[>84;0;0c",
                xtversion=f"tmux {major}.{minor}",
                osc_7501_capabilities="?" if at_least_3_9 else "",
            ),
            queries=QueryBehavior(
                decrqss_enabled=True,
                xtgettcap_enabled=False,
                kitty_keyboard_query_enabled=False,
            ),
            screen=ScreenBehavior(
                pending_wrap_phantom_col=True,
                ed3_clears_scrollback_on_alt=True,
                ed2_scrolls_primary_to_history=True,
                top_margin_scrolls_to_history=True,
                hpr_vpr_enabled=False,
                il_dl_resets_col=False,
                rep_wraps=at_least_3_9,
                decstr_enabled=False,
                declrmm_enabled=False,
                separate_alt_save_cursor=True,
                ris_alt_screen=RisAltScreenBehavior.KEEP_ACTIVE_SCREEN,
                allow_esc_k_title=True,
                sixel_erase_policy="cell_mask" if at_least_3_9 else "whole_image",
            ),
            input=InputBehavior(
                kitty_keyboard_enabled=False,
            ),
            unicode=UnicodeBehavior(
                vs15_narrows_wide_emoji=False,
            ),
        )


#: Default ``OSC 7`` ``file://`` hostnames accepted by
#: :class:`~libvt.terminal.Terminal`.
DEFAULT_OSC7_HOSTS: frozenset[str] = frozenset({"", "localhost"})


@dataclass(frozen=True, slots=True, kw_only=True)
class Policy:
    r"""Default-deny host security and strictness policy.

    Attributes
    ----------
    allow_title_report : bool
        Permit ``CSI 21 t`` window-title report replies (default ``False``).
    allow_checksum_report : bool
        Permit ``DECRQCRA`` rectangular checksum replies (default ``False``).
    allow_clipboard_read : bool
        Permit ``OSC 52 ; ... ; ?`` clipboard read replies (default ``False``).
    allow_clipboard_write : bool
        Emit :class:`~libvt.events.ClipboardWrite` events on ``OSC 52`` writes
        (default ``True``; no host clipboard is ever mutated by ``libvt``).
    allow_color_queries : bool
        Permit ``OSC 4 ; c ; ?``, ``OSC 10 ; ?`` through ``OSC 12 ; ?``, and
        ``CSI ? 996 n`` palette and color-scheme replies (default ``True``).
    allow_program_status_query : bool
        Permit ``OSC 7501 ; ?`` capability replies whenever
        ``profile.identity.osc_7501_capabilities`` is non-empty (default ``True``).
    allow_unsafe_uris : bool
        Allow schemes outside ``http://``, ``https://``, and ``mailto:`` in
        HTML ``<a href>`` output (default ``False``).
    allow_passthrough : bool
        Replay unwrapped ``DCS tmux; ESC ESC ... ST`` inner byte streams
        through a persistent passthrough parser in addition to emitting
        :class:`~libvt.events.Passthrough` (default ``False``, matching
        ``tmux``'s ``allow-passthrough off``).
    abort_dispatch_osc : bool
        When ``True``, dispatch an accumulated ``OSC`` string if interrupted by
        a non-``\`` ``ESC`` byte (matching ``tmux`` / ``Ghostty`` state-exit
        behavior). Defaults to ``False`` (DEC STD 070 abort-and-drop).
    osc7_hosts : frozenset[str] | None
        Lowercase hostnames in ``OSC 7`` ``file://<host>/...`` URIs permitted
        to update :attr:`~libvt.terminal.Terminal.cwd`. ``None`` (default)
        uses ``{"", "localhost"}`` on :class:`~libvt.terminal.Terminal` and
        automatically adds the local hostname in
        :func:`~libvt.aio.open_pty`.
    strict : bool
        Raise :exc:`~libvt.exc.ProtocolError` on unrecognized or overflowing
        escape sequences instead of ignoring or recording
        :class:`~libvt.events.UnhandledSequence` (default ``False``).
    track_graphics : bool
        Track ``SIXEL`` and Kitty ``APC G`` image metadata and grid
        placements (default ``True``).
    """

    allow_title_report: bool = False
    allow_checksum_report: bool = False
    allow_clipboard_read: bool = False
    allow_clipboard_write: bool = True
    allow_color_queries: bool = True
    allow_program_status_query: bool = True
    allow_unsafe_uris: bool = False
    allow_passthrough: bool = False
    abort_dispatch_osc: bool = False
    osc7_hosts: frozenset[str] | None = None
    strict: bool = False
    track_graphics: bool = True


@dataclass(frozen=True, slots=True, kw_only=True)
class Limits:
    """Resource ceilings protecting memory and CPU against hostile byte streams.

    Attributes
    ----------
    max_grapheme_codepoints : int
        Maximum Unicode codepoints stored in a single grid cell (default ``32``).
    max_csi_params : int
        Maximum parameter slots retained in a ``CSI`` or ``DCS`` header.
    max_osc_bytes : int
        Maximum payload bytes buffered for an ``OSC`` sequence.
    max_dcs_bytes : int
        Maximum payload bytes buffered for a ``DCS`` sequence (default
        ``8_388_608``, sized above ``max_apc_bytes`` so 4 MiB graphics wrapped
        in ``DCS tmux;`` fit without truncation).
    max_apc_bytes : int
        Maximum payload bytes buffered for an ``APC`` sequence.
    max_reply_bytes : int
        Maximum unread bytes queued in :meth:`~libvt.terminal.Terminal.drain_replies`.
    max_rep_count : int
        Maximum repeat count executed by ``REP`` (``CSI Ps b``).
    max_prompt_zones : int
        Maximum ``OSC 133`` prompt zones retained on a terminal.
    max_status_records : int
        Maximum concurrent ``OSC 7501`` task records retained in the store
        (default ``256``).
    max_events : int
        Maximum unread :data:`~libvt.events.Event` items retained when
        ``record_events=True``.
    max_event_bytes : int
        Maximum cumulative payload bytes retained across unread events when
        ``record_events=True`` (default ``16_777_216``).
    max_keyboard_stack : int
        Maximum entries per screen in the Kitty ``CSI u`` keyboard stack.
    max_recorder_bytes : int
        Maximum raw input bytes retained by :class:`~libvt.terminal.FlightRecorder`.
    max_images : int
        Maximum stored Kitty / ``SIXEL`` image metadata entries per screen
        (default ``256``).
    max_placements : int
        Maximum active + scrollback image placements retained per screen
        (default ``1_024``).
    max_image_dimension : int
        Maximum pixel width or height accepted for ``SIXEL`` or Kitty images
        (default ``10_000``).
    """

    max_grapheme_codepoints: int = 32
    max_csi_params: int = 32
    max_osc_bytes: int = 131_072
    max_dcs_bytes: int = 8_388_608
    max_apc_bytes: int = 4_194_304
    max_reply_bytes: int = 65_536
    max_rep_count: int = 4_096
    max_prompt_zones: int = 1_024
    max_status_records: int = 256
    max_events: int = 4_096
    max_event_bytes: int = 16_777_216
    max_keyboard_stack: int = 8
    max_recorder_bytes: int = 4_096
    max_images: int = 256
    max_placements: int = 1_024
    max_image_dimension: int = 10_000


#: Default modern VT500 / ``Ghostty``-aligned terminal profile.
DEFAULT_PROFILE: Profile = Profile()

#: ``tmux 3.8a`` inner-pane compatibility profile.
TMUX_PROFILE: Profile = Profile.tmux("3.8a")

#: Default host security and query policy.
DEFAULT_POLICY: Policy = Policy()

#: Default policy for :func:`~libvt.tmux.decode_tmux_capture`.
TMUX_CAPTURE_POLICY: Policy = Policy(allow_passthrough=False)

#: Default memory and sequence-size ceilings.
DEFAULT_LIMITS: Limits = Limits()

__all__ = [
    "DEFAULT_LIMITS",
    "DEFAULT_OSC7_HOSTS",
    "DEFAULT_POLICY",
    "DEFAULT_PROFILE",
    "TMUX_CAPTURE_POLICY",
    "TMUX_PROFILE",
    "AmbiguousWidth",
    "Charset",
    "ColorScheme",
    "Identity",
    "InputBehavior",
    "Limits",
    "Policy",
    "Profile",
    "QueryBehavior",
    "RisAltScreenBehavior",
    "ScreenBehavior",
    "SixelErasePolicy",
    "UnicodeBehavior",
]
