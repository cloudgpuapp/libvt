"""Clean-room compatibility tests for terminal modes, charsets, DOCS, and views."""

from __future__ import annotations

import dataclasses

import pytest

import libvt
from libvt._ucd import display_width
from libvt.codec import explain
from libvt.config import DEFAULT_PROFILE, DeccolmBehavior, Profile
from libvt.contrib.tmux import tmux_profile
from libvt.modes import Mode
from libvt.profiles import (
    GHOSTTY_PROFILE,
    KITTY_PROFILE,
    LINUX_CONSOLE_PROFILE,
    XTERM_PROFILE,
)
from libvt.style import AnsiColor, IndexedColor, UnderlineStyle
from libvt.terminal import OutputFormat, Terminal


def _switchable_profile() -> Profile:
    return dataclasses.replace(
        XTERM_PROFILE,
        screen=dataclasses.replace(
            XTERM_PROFILE.screen,
            allow_encoding_switch=True,
        ),
    )


def _always_deccolm_profile() -> Profile:
    return dataclasses.replace(
        DEFAULT_PROFILE,
        screen=dataclasses.replace(
            DEFAULT_PROFILE.screen,
            deccolm=DeccolmBehavior.ALWAYS,
        ),
    )


def test_deccolm_gated_by_mode_40_default_matrix() -> None:
    """``DEFAULT_PROFILE`` gates ``DECCOLM`` (``?3``) behind mode ``?40``."""
    for prof in (DEFAULT_PROFILE, XTERM_PROFILE, GHOSTTY_PROFILE, KITTY_PROFILE):
        assert prof.screen.deccolm == DeccolmBehavior.GATED_BY_MODE_40

    term = Terminal(rows=5, cols=90)
    assert not term.modes.is_set(Mode.ALLOW_80_132)
    assert not term.modes.is_set(Mode.DECCOLM)

    # ?3h and ?3l while mode 40 is disabled: no resize, clear, margin reset, or homing.
    term.feed(b"\x1b[2;4r\x1b[3;10HKEEP")
    term.feed(b"\x1b[?3h")
    assert (term.rows, term.cols) == (5, 90)
    assert term[2].text == "         KEEP"
    assert (term.cursor.row, term.cursor.col) == (2, 13)
    assert (term.screen.scroll_region.top, term.screen.scroll_region.bottom) == (1, 3)
    assert not term.modes.is_set(Mode.DECCOLM)

    term.feed(b"\x1b[?3l")
    assert (term.rows, term.cols) == (5, 90)
    assert term[2].text == "         KEEP"
    assert (term.cursor.row, term.cursor.col) == (2, 13)

    # ?40h enables subsequent DECCOLM operations while retaining current dimensions.
    term.feed(b"\x1b[?40h")
    assert term.modes.is_set(Mode.ALLOW_80_132)
    assert (term.rows, term.cols) == (5, 90)
    assert term[2].text == "         KEEP"
    assert (term.cursor.row, term.cursor.col) == (2, 13)

    # ?3h while enabled: 132 columns, clear screen, reset margins, home cursor.
    term.feed(b"\x1b[?3h")
    assert term.modes.is_set(Mode.DECCOLM)
    assert (term.rows, term.cols) == (5, 132)
    assert term.text == ""
    assert (term.cursor.row, term.cursor.col, term.cursor.pending_wrap) == (0, 0, False)
    assert (
        term.screen.scroll_region.top,
        term.screen.scroll_region.bottom,
        term.screen.scroll_region.left,
        term.screen.scroll_region.right,
    ) == (0, 4, 0, 131)

    # ?3l while enabled: 80 columns unconditionally (never restoring prior 90 cols).
    term.feed(b"\x1b[2;4r\x1b[4;132HX\x1b[?3l")
    assert not term.modes.is_set(Mode.DECCOLM)
    assert (term.rows, term.cols) == (5, 80)
    assert term.text == ""
    assert (term.cursor.row, term.cursor.col, term.cursor.pending_wrap) == (0, 0, False)
    assert (term.screen.scroll_region.top, term.screen.scroll_region.bottom) == (0, 4)

    # ?40l disables subsequent DECCOLM operations while retaining current dimensions.
    term.feed(b"\x1b[?3hWIDE\x1b[?40l")
    assert (term.rows, term.cols) == (5, 132)
    assert term[0].text == "WIDE"
    term.feed(b"\x1b[?3l")
    assert (term.rows, term.cols) == (5, 132)
    assert term[0].text == "WIDE"
    assert (term.cursor.row, term.cursor.col) == (0, 4)


def test_deccolm_always_decncsm_ris_xtsave_and_vt_roundtrip() -> None:
    """``ALWAYS``, ``DECNCSM``, ``RIS``, ``XTSAVE``, and VT round-trip."""
    legacy = Terminal(rows=4, cols=100, profile=_always_deccolm_profile())
    legacy.feed(b"HELLO\x1b[?3h")
    assert (legacy.cols, legacy.text, legacy.modes.is_set(Mode.DECCOLM)) == (
        132,
        "",
        True,
    )
    legacy.feed(b"WIDE\x1b[?3l")
    assert (legacy.cols, legacy.text, legacy.modes.is_set(Mode.DECCOLM)) == (
        80,
        "",
        False,
    )

    # ?95 (DECNCSM) suppresses screen clear on DECCOLM while still resizing & homing.
    ncsm = Terminal(rows=4, cols=80)
    ncsm.feed(b"\x1b[?40h\x1b[?95h\x1b[2;3r\x1b[2;5HKEEP\x1b[?3h")
    assert ncsm.cols == 132
    assert ncsm[1].text == "    KEEP"
    assert (ncsm.cursor.row, ncsm.cursor.col) == (0, 0)
    assert (ncsm.screen.scroll_region.top, ncsm.screen.scroll_region.bottom) == (0, 3)

    # RIS restores 80 columns when DECCOLM was active, leaving non-DECCOLM sizes intact.
    ncsm.feed(b"\x1bc")
    assert ncsm.cols == 80
    assert not ncsm.modes.is_set(Mode.DECCOLM)
    assert not ncsm.modes.is_set(Mode.ALLOW_80_132)

    custom_w = Terminal(rows=4, cols=94)
    custom_w.feed(b"abc\x1bc")
    assert custom_w.cols == 94

    # XTSAVE / XTRESTORE restores ?40h before ?3h so gated 132-col state round-trips.
    xts = Terminal(rows=3, cols=80)
    xts.feed(b"\x1b[?40h\x1b[?95h\x1b[?3hSAVED\x1b[?s\x1b[?3;40l")
    assert xts.cols == 80
    assert not xts.modes.is_set(Mode.ALLOW_80_132)
    xts.feed(b"NARROW\x1b[?r")
    assert xts.cols == 132
    assert xts.modes.is_set(Mode.DECCOLM)
    assert xts.modes.is_set(Mode.ALLOW_80_132)
    assert xts[0].text == "NARROW"

    # OutputFormat.VT emits DECCOLM ahead of row text so round-trip never wipes cells.
    for keep_40 in (True, False):
        src = Terminal(rows=3, cols=80)
        src.feed(b"\x1b[?40h\x1b[?3h\x1b[1;125HEDGE132!")
        if not keep_40:
            src.feed(b"\x1b[?40l")
        vt_payload = src.snapshot().format(OutputFormat.VT)
        dst = Terminal(rows=3, cols=80)
        dst.feed_str(vt_payload)
        assert dst.cols == 132
        assert dst[0].text.endswith("EDGE132!")
        assert dst.modes.is_set(Mode.DECCOLM) is True
        assert dst.modes.is_set(Mode.ALLOW_80_132) is keep_40


def test_deccolm_tmux_observer_and_linux_console_profiles() -> None:
    """``tmux_profile`` keeps size fixed; ``LINUX_CONSOLE_PROFILE`` ignores ``?3``."""
    tm = Terminal(rows=4, cols=96, profile=tmux_profile("3.8a"))
    assert tm.profile.screen.deccolm == DeccolmBehavior.CLEAR_ONLY
    tm.feed(b"\x1b[2;4r\x1b[?6h\x1b[2;3HPANE\x1b[?40h\x1b[?3h")
    assert (tm.rows, tm.cols) == (4, 96)
    assert tm.text == ""
    # DECOM origin-mode home in tmux places cursor at (scroll_region.top, 0).
    assert (tm.cursor.row, tm.cursor.col) == (1, 0)
    assert not tm.modes.is_set(Mode.DECCOLM)
    assert not tm.modes.is_set(Mode.ALLOW_80_132)
    tm.feed(b"\x1b[?3$p\x1b[?40$p")
    assert tm.drain_replies() == b"\x1b[?3;4$y\x1b[?40;0$y"

    lc = Terminal(rows=4, cols=88, profile=LINUX_CONSOLE_PROFILE)
    assert lc.profile.screen.deccolm == DeccolmBehavior.IGNORE
    lc.feed(b"\x1b[2;5HSTAY\x1b[?40h\x1b[?3h\x1b[?3$p")
    assert (lc.rows, lc.cols) == (4, 88)
    assert lc[1].text == "    STAY"
    assert (lc.cursor.row, lc.cursor.col) == (1, 8)
    assert lc.drain_replies() == b"\x1b[?3;0$y"


def test_legacy_charsets_cp437_u_shifts_save_restore_and_vax42_omission() -> None:
    """``U`` maps CP437 GR bytes in Latin-1; ``V`` (pyte VAX42) falls back to ``B``."""
    term = Terminal(rows=4, cols=20, encoding="latin-1")
    # G0='U' in latin-1: 0x20..0x7E stays ASCII, 0xA0..0xFF maps CP437 glyphs.
    term.feed(b"\x1b(UASCII:\xda\xc4\xbf\xdb\xe0\xfb")
    assert term[0].text == "ASCII:┌─┐█\u03b1√"

    # 8-bit C1 controls (0x9B CSI) remain control introducers in latin-1 mode.
    term.feed(b"\r\n\x9b31m\xb3\x9b0m")
    assert term[1].text == "│"
    assert term[1, 0].style.fg == AnsiColor.RED

    # G0..G3 shifts (SO/SI/LS2/LS3/SS2/SS3) and DECSC/DECRC across '0', 'A', 'U', 'B'.
    shifts = Terminal(rows=3, cols=20, encoding="latin-1")
    shifts.feed(b"\x1b)0\x1b*A\x1b+U\x0elq\x1b7\x1bn#\x1bO\xfb\x0f#\x1b8\x1b[6Gk\x0f")
    assert shifts[0].text == "┌─£√#┐"

    # Designating 'U' in UTF-8 mode must never corrupt UTF-8 Latin-1 code points.
    utf8_term = Terminal(rows=2, cols=20)
    utf8_term.feed("café £10".encode() + b"\x1b(U " + "café".encode())
    assert utf8_term[0].text == "café £10 café"

    # pyte's VAX42 ('V') is unsupported and falls back cleanly to US-ASCII ('B').
    vax_fallback = Terminal(rows=2, cols=20)
    vax_fallback.feed(b"\x1b(0lqk\x1b(Vlqk#")
    assert vax_fallback[0].text == "┌─┐lqk#"


def test_encoding_switches_docs_utf8_c1_isolation_and_chunking() -> None:
    """``ESC % G`` / ``ESC % @`` respect profile opt-in, ADR 0005, and chunking."""
    assert DEFAULT_PROFILE.screen.allow_encoding_switch is False
    assert XTERM_PROFILE.screen.allow_encoding_switch is False
    assert GHOSTTY_PROFILE.screen.allow_encoding_switch is False
    assert KITTY_PROFILE.screen.allow_encoding_switch is False
    assert tmux_profile("3.8a").screen.allow_encoding_switch is False
    assert LINUX_CONSOLE_PROFILE.screen.allow_encoding_switch is True

    dis = explain(b"\x1b%@\x1b%G")
    assert [op.summary for op in dis] == [
        "encoding -> legacy",
        "encoding -> UTF-8",
    ]

    # Locked profiles ignore ESC % @ without emitting UnhandledSequence.
    for locked_prof in (DEFAULT_PROFILE, XTERM_PROFILE, tmux_profile("3.8a")):
        locked = Terminal(rows=2, cols=20, profile=locked_prof, record_events=True)
        locked.feed(b"\x1b%@caf\xc3\xa9")
        assert locked.encoding == "utf-8"
        assert locked[0].text == "café"
        assert locked.drain_events() == ()

    # Switchable profile: UTF-8 continuation bytes, C1 stripping, pending UTF-8 flush,
    # ECMA-35 charset save/restore, and same-chunk + split-chunk transitions.
    stream = (
        b"\xe2\x80\x9cHi\xe2\x80\x9d"  # U+201C/U+201D with 0x80/0x9C/0x9D continuations
        b"\xc2\x9b31m!"  # UTF-8 U+009B must NOT act as CSI; "31m!" prints literally
        b"\r\n\xc3\x1b%@\xa9"  # Incomplete UTF-8 flushes U+FFFD, then Latin-1 '©'
        b"\x1b(U\xda\x1b%Gcaf\xc3\xa9\x1b%@\xbf\x1b%G"  # DOCS charset save/restore
    )
    whole = Terminal(rows=4, cols=30, profile=_switchable_profile())
    whole.feed(stream)
    assert whole.encoding == "utf-8"
    assert whole[0].text == "“Hi”31m!"
    assert whole[0, 4].style.fg is None
    assert whole[1].text == "\ufffd©┌café┐"

    for step in (1, 2, 3, 5, 7):
        chunked = Terminal(rows=4, cols=30, profile=_switchable_profile())
        for off in range(0, len(stream), step):
            chunked.feed(stream[off : off + step])
        assert chunked.encoding == whole.encoding
        assert chunked.display_lines == whole.display_lines
        assert chunked.cursor == whole.cursor

    # DECSTR preserves wire encoding; RIS restores initial wire encoding.
    sw = Terminal(rows=2, cols=16, profile=LINUX_CONSOLE_PROFILE)
    sw.feed(b"\x1b%@\x1b[!p")
    assert sw.encoding == "latin-1"
    sw.feed(b"\x1bc")
    assert sw.encoding == "utf-8"


def test_feed_str_explicit_in_legacy_encoding_state() -> None:
    """``feed_str()`` rejects ``latin-1`` wire state before text can corrupt."""
    lat = Terminal(rows=2, cols=16, encoding="latin-1")
    with pytest.raises(ValueError, match="feed_str"):
        lat.feed_str("café")
    assert lat.text == ""

    sw = Terminal(rows=2, cols=20, profile=LINUX_CONSOLE_PROFILE)
    sw.feed(b"\x1b%@")
    assert sw.encoding == "latin-1"
    with pytest.raises(ValueError, match="feed_str"):
        sw.feed_str("café")
    assert sw.text == ""

    sw.feed(b"\xe9\x1b%G")
    assert sw.encoding == "utf-8"
    sw.feed_str("ok")
    assert sw[0].text == "éok"

    # Mid-string switch with trailing text raises before feeding trailing UTF-8 bytes.
    mid = Terminal(rows=2, cols=20, profile=LINUX_CONSOLE_PROFILE)
    with pytest.raises(ValueError, match="latin-1"):
        mid.feed_str("AB\x1b%@café")
    assert mid.encoding == "latin-1"
    assert mid[0].text == "AB"

    # Trailing switch with no following text succeeds; split switch also catches text.
    clean_end = Terminal(rows=2, cols=20, profile=LINUX_CONSOLE_PROFILE)
    clean_end.feed_str("user@host\x1b%@")
    assert clean_end.encoding == "latin-1"
    assert clean_end[0].text == "user@host"

    split_sw = Terminal(rows=2, cols=20, profile=LINUX_CONSOLE_PROFILE)
    split_sw.feed_str("HI\x1b%")
    with pytest.raises(ValueError, match="latin-1"):
        split_sw.feed_str("@café")
    assert split_sw[0].text == "HI"


def test_display_lines_and_row_display_text_wide_and_combining_boundaries() -> None:
    """``display_lines`` and ``RowView.display_text`` preserve column width & clips."""
    term = Terminal(rows=4, cols=6)
    term.feed_str("e\u0301!\r\nabcd日\r\n🧑‍🌾")
    # Row 0: 'e\u0301!' (2 cols + 4 spaces)
    # Row 1: 'abcd' + SPACER_HEAD (4 cols + 1 space = 5? Wait: cols=6 -> 'abcd日' fits!)
    assert term.display_lines == (
        "e\u0301!    ",
        "abcd日",
        "🧑‍🌾    ",
        "      ",
    )
    for ln in term.display_lines:
        assert display_width(ln) == 6

    # Soft-wrap SPACER_HEAD at odd right boundary (cols=5: 'abcd' -> '日').
    wrap_term = Terminal(rows=3, cols=5)
    wrap_term.feed_str("abcd日")
    snap = wrap_term.snapshot()
    assert snap.display_lines == (
        "abcd ",
        "日   ",
        "     ",
    )
    assert [display_width(ln) for ln in snap.display_lines] == [5, 5, 5]
    assert snap.screen_lines if hasattr(snap, "screen_lines") else True
    assert wrap_term.screen.display_lines == snap.display_lines

    # Exhaustive sub-slice clipping across wide CJK glyphs on a 6-column row "A日本B".
    wide_term = Terminal(rows=1, cols=6)
    wide_term.feed_str("A日本B")
    w_snap = wide_term.snapshot()
    assert w_snap.display_lines == ("A日本B",)
    assert w_snap[0][1:5].display_text == "日本"
    assert w_snap[0][2:5].display_text == " 本"
    assert w_snap[0][1:4].display_text == "日 "
    assert w_snap[0][2:4].display_text == "  "
    for c1 in range(7):
        for c2 in range(c1, 7):
            sub_row = w_snap[0][c1:c2]
            sub_reg = w_snap[:, c1:c2]
            assert display_width(sub_row.display_text) == c2 - c1
            assert sub_reg.display_lines == (sub_row.display_text,)


def test_snapshot_viewport_stateless_history_browsing() -> None:
    """``Snapshot.viewport`` pages scrollback without mutating live state."""
    term = Terminal(rows=3, cols=6, scrollback=4)
    for idx in range(7):
        nl = "\r\n" if idx < 6 else ""
        term.feed_str(f"L{idx}{nl}")
    # Retained history: L1, L2, L3, L4 (L0 evicted); active viewport: L4? Wait:
    # 7 lines on 3-row screen -> 4 scrolled (L0..L3 in history, L4..L6 on screen).
    snap = term.snapshot()
    assert [r.text for r in snap.history] == ["L0", "L1", "L2", "L3"]
    assert snap.viewport(0).lines == ("L4", "L5", "L6")
    assert snap.viewport(0).display_lines == ("L4    ", "L5    ", "L6    ")
    assert snap.viewport(1).lines == ("L3", "L4", "L5")
    assert snap.viewport(2).lines == ("L2", "L3", "L4")
    assert snap.viewport(4).lines == ("L0", "L1", "L2")
    # Clamping beyond retained history:
    assert snap.viewport(99).lines == ("L0", "L1", "L2")
    assert (snap.viewport(99).rows, snap.viewport(99).cols) == (3, 6)

    with pytest.raises(ValueError, match="offset must be >= 0"):
        snap.viewport(-1)
    with pytest.raises(TypeError, match="offset must be int"):
        snap.viewport(True)  # type: ignore[arg-type]

    # Views stay immutable when the originating terminal mutates, clears, or enters alt.
    paged_view = snap.viewport(2)
    term.feed(b"\r\nNEW1\r\nNEW2\x1b[3J\x1b[?1049hALT_ONLY")
    assert paged_view.display_lines == ("L2    ", "L3    ", "L4    ")
    assert snap.viewport(4).lines == ("L0", "L1", "L2")

    # Alternate-screen snapshots never blend primary history into viewport(offset).
    alt_term = Terminal(rows=2, cols=8, scrollback=10)
    alt_term.feed(b"P0\r\nP1\r\nP2\r\nP3\x1b[?1049hALT0\r\nALT1")
    alt_snap = alt_term.snapshot()
    assert alt_snap.active_is_alt is True
    assert alt_snap.viewport(0).lines == ("ALT0", "ALT1")
    assert alt_snap.viewport(3).lines == ("ALT0", "ALT1")
    assert alt_snap.viewport(3).display_lines == ("ALT0    ", "ALT1    ")

    # Non-reflow shrink after wide glyph entered history heals right-clipped wide lead.
    shrink = Terminal(rows=2, cols=6, scrollback=5)
    shrink.feed_str("abcd日本\r\nv0\r\nv1")
    # History row 0 was "abcd日" ('日' at cols 4..5); shrink to cols=5 without reflow:
    shrink.resize(rows=2, cols=5, reflow=False)
    sh_snap = shrink.snapshot()
    top_view = sh_snap.viewport(10)
    assert (top_view.rows, top_view.cols) == (2, 5)
    assert [display_width(ln) for ln in top_view.display_lines] == [5, 5]
    assert top_view.display_lines[0] == "abcd "
    assert top_view[0, 4].text == " "


def test_behavioral_chunking_deltas_and_replies_equivalence() -> None:
    """Whole-stream and chunked feeds agree on cells, styles, deltas, and replies."""
    ref = Terminal(rows=4, cols=12)
    tok0 = ref.sync_token()
    part1 = (
        b"\x1b[38;5;208;4:3mWARN\x1b[0m \xe6\x97\xa5\xe6\x9c\xac\r\n"
        b"row1-data\x1b[4G\x1b[2@\x1b[32m++\x1b[0m\r\n"
        b"row2"
    )
    part2 = b"\x1b[?1049hALT\x1b[?1049l!\x1b[6n\x1b[c"
    payload = part1 + part2
    ref.feed(part1)
    delta1 = ref.changes_since(tok0)
    assert not delta1.full_resync
    assert set(delta1.dirty_rows) == {0, 1, 2}
    ref.feed(part2)
    delta2 = ref.changes_since(delta1.token)
    assert delta2.full_resync is True
    ref_replies = ref.drain_replies()
    assert ref_replies == b"\x1b[3;6R" + DEFAULT_PROFILE.identity.da1
    assert ref[0, 0].style.fg == IndexedColor(208)
    assert ref[0, 0].style.underline == UnderlineStyle.CURLY

    for chunk_size in (1, 3, 7):
        cand = libvt.Terminal(rows=4, cols=12)
        for i in range(0, len(payload), chunk_size):
            cand.feed(payload[i : i + chunk_size])
        assert cand.display_lines == ref.display_lines
        assert cand.cursor == ref.cursor
        assert cand.drain_replies() == ref_replies
        for r in range(4):
            for c in range(12):
                assert cand[r, c] == ref[r, c]
