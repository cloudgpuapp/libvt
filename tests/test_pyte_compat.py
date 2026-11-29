"""Clean-room compatibility tests for terminal modes, charsets, and DOCS."""

from __future__ import annotations

import dataclasses

import pytest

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
from libvt.style import AnsiColor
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

    term.feed(b"\x1b[?40h")
    assert term.modes.is_set(Mode.ALLOW_80_132)
    assert (term.rows, term.cols) == (5, 90)
    assert term[2].text == "         KEEP"
    assert (term.cursor.row, term.cursor.col) == (2, 13)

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

    term.feed(b"\x1b[2;4r\x1b[4;132HX\x1b[?3l")
    assert not term.modes.is_set(Mode.DECCOLM)
    assert (term.rows, term.cols) == (5, 80)
    assert term.text == ""
    assert (term.cursor.row, term.cursor.col, term.cursor.pending_wrap) == (0, 0, False)
    assert (term.screen.scroll_region.top, term.screen.scroll_region.bottom) == (0, 4)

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

    ncsm = Terminal(rows=4, cols=80)
    ncsm.feed(b"\x1b[?40h\x1b[?95h\x1b[2;3r\x1b[2;5HKEEP\x1b[?3h")
    assert ncsm.cols == 132
    assert ncsm[1].text == "    KEEP"
    assert (ncsm.cursor.row, ncsm.cursor.col) == (0, 0)
    assert (ncsm.screen.scroll_region.top, ncsm.screen.scroll_region.bottom) == (0, 3)

    ncsm.feed(b"\x1bc")
    assert ncsm.cols == 80
    assert not ncsm.modes.is_set(Mode.DECCOLM)
    assert not ncsm.modes.is_set(Mode.ALLOW_80_132)

    custom_w = Terminal(rows=4, cols=94)
    custom_w.feed(b"abc\x1bc")
    assert custom_w.cols == 94

    xts = Terminal(rows=3, cols=80)
    xts.feed(b"\x1b[?40h\x1b[?95h\x1b[?3hSAVED\x1b[?s\x1b[?3;40l")
    assert xts.cols == 80
    assert not xts.modes.is_set(Mode.ALLOW_80_132)
    xts.feed(b"NARROW\x1b[?r")
    assert xts.cols == 132
    assert xts.modes.is_set(Mode.DECCOLM)
    assert xts.modes.is_set(Mode.ALLOW_80_132)
    assert xts[0].text == "NARROW"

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
    term.feed(b"\x1b(UASCII:\xda\xc4\xbf\xdb\xe0\xfb")
    assert term[0].text == "ASCII:┌─┐█\u03b1√"

    term.feed(b"\r\n\x9b31m\xb3\x9b0m")
    assert term[1].text == "│"
    assert term[1, 0].style.fg == AnsiColor.RED

    shifts = Terminal(rows=3, cols=20, encoding="latin-1")
    shifts.feed(b"\x1b)0\x1b*A\x1b+U\x0elq\x1b7\x1bn#\x1bO\xfb\x0f#\x1b8\x1b[6Gk\x0f")
    assert shifts[0].text == "┌─£√#┐"

    utf8_term = Terminal(rows=2, cols=20)
    utf8_term.feed("café £10".encode() + b"\x1b(U " + "café".encode())
    assert utf8_term[0].text == "café £10 café"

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

    for locked_prof in (DEFAULT_PROFILE, XTERM_PROFILE, tmux_profile("3.8a")):
        locked = Terminal(rows=2, cols=20, profile=locked_prof, record_events=True)
        locked.feed(b"\x1b%@caf\xc3\xa9")
        assert locked.encoding == "utf-8"
        assert locked[0].text == "café"
        assert locked.drain_events() == ()

    stream = (
        b"\xe2\x80\x9cHi\xe2\x80\x9d"
        b"\xc2\x9b31m!"
        b"\r\n\xc3\x1b%@\xa9"
        b"\x1b(U\xda\x1b%Gcaf\xc3\xa9\x1b%@\xbf\x1b%G"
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
        assert chunked.lines == whole.lines
        assert chunked.cursor == whole.cursor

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

    mid = Terminal(rows=2, cols=20, profile=LINUX_CONSOLE_PROFILE)
    with pytest.raises(ValueError, match="latin-1"):
        mid.feed_str("AB\x1b%@café")
    assert mid.encoding == "latin-1"
    assert mid[0].text == "AB"

    clean_end = Terminal(rows=2, cols=20, profile=LINUX_CONSOLE_PROFILE)
    clean_end.feed_str("user@host\x1b%@")
    assert clean_end.encoding == "latin-1"
    assert clean_end[0].text == "user@host"

    split_sw = Terminal(rows=2, cols=20, profile=LINUX_CONSOLE_PROFILE)
    split_sw.feed_str("HI\x1b%")
    with pytest.raises(ValueError, match="latin-1"):
        split_sw.feed_str("@café")
    assert split_sw[0].text == "HI"
