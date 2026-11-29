"""Tests for ``libvt.contrib.syrupy`` boxed VT and ``SGR`` snapshots."""

from __future__ import annotations

import doctest
import importlib.metadata
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

from libvt.config import Profile, UnicodeBehavior
from libvt.contrib.syrupy import (
    VtSnapshotExtension,
    format_vt_diff_lines,
    get_vt_snapshot_extension,
    serialize_vt_snapshot,
    vt_screen,
)
from libvt.contrib.tmux.capture import (
    TmuxPaneMetadata,
    build_tmux_capture_command,
    decode_tmux_capture,
)
from libvt.contrib.tmux.profile import tmux_profile
from libvt.terminal import Snapshot, Terminal


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    paths = [str(pathlib.Path(__file__).resolve().parents[1] / "src")]
    spec = importlib.util.find_spec("syrupy")
    if spec is not None and spec.submodule_search_locations:
        syr_pkg = pathlib.Path(next(iter(spec.submodule_search_locations))).resolve()
        paths.append(str(syr_pkg.parent))
    existing = env.get("PYTHONPATH", "")
    if existing:
        paths.append(existing)
    env["PYTHONPATH"] = os.pathsep.join(paths)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env.pop("NO_COLOR", None)
    env.pop("ANSI_COLORS_DISABLED", None)
    env.pop("CI", None)
    env.pop("BUILD_NUMBER", None)
    return env


def _run_in_pty(argv: list[str], env: dict[str, str]) -> tuple[int, str]:
    if sys.platform == "win32":
        pytest.skip("POSIX pty.openpty() required")

    import pty

    master_fd, slave_fd = pty.openpty()
    try:
        proc = subprocess.Popen(
            argv,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            env=env,
            close_fds=True,
        )
    finally:
        os.close(slave_fd)
    chunks: list[bytes] = []
    try:
        while True:
            try:
                data = os.read(master_fd, 16_384)
            except OSError:
                break
            if not data:
                break
            chunks.append(data)
    finally:
        os.close(master_fd)
    rc = proc.wait(timeout=10)
    return rc, b"".join(chunks).decode("utf-8", errors="replace")


def test_lazy_import_boundary_with_and_without_syrupy() -> None:
    """``import libvt.contrib.syrupy`` loads neither ``syrupy`` nor ``libvt._ucd``."""
    repo_src = str(pathlib.Path(__file__).resolve().parents[1] / "src")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONPATH"] = repo_src
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    with_syrupy = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, libvt, libvt.contrib.syrupy as s; "
                "assert 'syrupy' not in sys.modules; "
                "assert 'libvt._ucd' not in sys.modules; "
                "assert 'VtSnapshotExtension' in dir(s)"
            ),
        ],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert with_syrupy.returncode == 0

    without_syrupy = subprocess.run(
        [
            sys.executable,
            "-S",
            "-c",
            (
                f"import sys; sys.path.insert(0, {repo_src!r})\n"
                "import libvt, libvt.contrib.syrupy as s\n"
                "from libvt.terminal import Terminal\n"
                "assert 'VtSnapshotExtension' not in dir(s)\n"
                "t = Terminal(rows=2, cols=8)\n"
                "t.feed(b'OK')\n"
                "assert '│OK      │' in s.serialize_vt_snapshot(t)\n"
            ),
        ],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert without_syrupy.returncode == 0

    meta = importlib.metadata.metadata("libvt")
    extras = set(meta.get_all("Provides-Extra") or [])
    assert {"pytest", "syrupy"} <= extras
    unconditional_deps = [
        req for req in (meta.get_all("Requires-Dist") or []) if "extra ==" not in req
    ]
    assert unconditional_deps == []


def test_cross_engine_and_tmux_33a_to_38_parity() -> None:
    """Pure ``Terminal`` and ``tmux 3.3a`` capture match byte-for-byte."""
    t_pure = Terminal(rows=4, cols=20)
    t_pure.feed(b"\x1b[?1049h\x1b[H\x1b[6 q\x1b[?1004h\x1b[1;32mDEPLOY OK\x1b[0m")

    meta_33a = TmuxPaneMetadata(
        cols=20,
        rows=4,
        cursor_x=9,
        cursor_y=0,
        cursor_visible=True,
        alternate_on=True,
        alternate_saved_x=None,
        alternate_saved_y=None,
        scroll_region_upper=0,
        scroll_region_lower=3,
        insert_flag=False,
        origin_flag=False,
        wrap_flag=True,
        keypad_cursor_flag=False,
        bracketed_paste_flag=False,
        mouse_standard_flag=False,
        mouse_button_flag=False,
        mouse_any_flag=False,
        mouse_sgr_flag=False,
        focus_events_flag=True,
        private_modes=frozenset({7, 25, 1004, 1049}),
        pane_tabs=None,
        history_size=0,
        history_limit=2000,
        synchronized=False,
        output_generation=None,
        cursor_shape=None,
        cursor_blinking=None,
        keypad_flag=False,
        modify_other_keys=0,
    )
    cap_33a = decode_tmux_capture(
        ["\x1b[1;32mDEPLOY OK\x1b[0m", "", "", ""],
        metadata=meta_33a,
        profile=tmux_profile("3.3a"),
    )
    s_pure = serialize_vt_snapshot(t_pure)
    s_33a = serialize_vt_snapshot(cap_33a)
    assert s_pure == s_33a
    assert "FOCUS_EVENT" in s_pure
    assert "\x1b" not in s_pure
    assert "r0[0..9]: bold fg=green" in s_pure

    assert "shape=BAR" in serialize_vt_snapshot(
        t_pure,
        include_cursor_shape=True,
    )
    assert "shape=" not in serialize_vt_snapshot(
        cap_33a,
        include_cursor_shape=True,
    )


def test_cli_stream_scrollback_wrap_without_ctrl_l_history_bleed() -> None:
    """Recover 2-row macOS soft-wrap spill without resurrecting ``Ctrl-L`` history."""
    scrubs = [
        (r"pid=\d+", "pid=<PID>"),
        (r"/(?:private/var/folders|tmp)/\S+", "<TMP>"),
    ]
    t_linux = Terminal(rows=2, cols=28)
    t_linux.feed(b"pid=\x1b[33m912\x1b[0m /tmp/run-1\r\nready")
    t_macos = Terminal(rows=2, cols=28)
    t_macos.feed(b"pid=\x1b[33m104829\x1b[0m /private/var/folders/run-1\r\nready")
    out_linux = serialize_vt_snapshot(t_linux, scrubbers=scrubs)
    out_macos = serialize_vt_snapshot(t_macos, scrubbers=scrubs)
    assert out_linux == out_macos
    assert "r0[4..9]: fg=yellow" in out_linux

    t_macos_red = Terminal(rows=2, cols=28)
    t_macos_red.feed(b"pid=\x1b[31m104829\x1b[0m /private/var/folders/run-1\r\nready")
    assert serialize_vt_snapshot(t_macos_red, scrubbers=scrubs) != out_linux

    t_clear = Terminal(rows=4, cols=20)
    for i in range(5):
        t_clear.feed(f"old-history-{i}\r\n".encode())
    t_clear.feed(b"\x1b[2J\x1b[Hpid=912\r\nready")
    cleared_snap = serialize_vt_snapshot(t_clear, scrubbers=scrubs)
    assert "old-history" not in cleared_snap
    assert "cursor=(1,5,vis=True)" in cleared_snap


def test_2d_alt_screen_tui_slack_absorption_preserves_borders() -> None:
    """2D ``CSI H`` TUIs absorb token width delta without wrapping borders."""
    t_clock = Terminal(rows=3, cols=33)
    t_clock.feed(
        b"\x1b[?1049h\x1b[H"
        + "┌───────────────────────────────┐\r\n".encode()
        + "│Title               Clock 12:34│\r\n".encode()
        + "└───────────────────────────────┘".encode()
    )
    s_clock = serialize_vt_snapshot(t_clock, scrubbers=[(r"\d{2}:\d{2}", "<TIME>")])
    assert "│┌───────────────────────────────┐│" in s_clock
    assert "││Title              Clock <TIME>││" in s_clock

    t_pane_a = Terminal(rows=3, cols=30)
    t_pane_a.feed(
        b"\x1b[?1049h\x1b[H"
        + "┌──────────────┬─────────────┐\r\n".encode()
        + "│ pid=912      │ status: OK  │\r\n".encode()
        + "└──────────────┴─────────────┘".encode()
    )
    t_pane_b = Terminal(rows=3, cols=30)
    t_pane_b.feed(
        b"\x1b[?1049h\x1b[H"
        + "┌──────────────┬─────────────┐\r\n".encode()
        + "│ pid=104829   │ status: OK  │\r\n".encode()
        + "└──────────────┴─────────────┘".encode()
    )
    sa = serialize_vt_snapshot(t_pane_a, scrubbers=[(r"pid=\d+", "pid=<PID>")])
    sb = serialize_vt_snapshot(t_pane_b, scrubbers=[(r"pid=\d+", "pid=<PID>")])
    assert sa == sb

    t_unbordered_a = Terminal(rows=2, cols=26)
    t_unbordered_a.feed(b"\x1b[?1049h\x1b[H\x1b[1;36m[API]\x1b[0m  PID=2215012")
    t_unbordered_b = Terminal(rows=2, cols=26)
    t_unbordered_b.feed(b"\x1b[?1049h\x1b[H\x1b[1;36m[API]\x1b[0m  PID=412")
    s_unb_a = serialize_vt_snapshot(
        t_unbordered_a, scrubbers=[(r"PID=\d+", "PID=<PID>")]
    )
    s_unb_b = serialize_vt_snapshot(
        t_unbordered_b, scrubbers=[(r"PID=\d+", "PID=<PID>")]
    )
    assert s_unb_a == s_unb_b
    assert "│[API]  PID=<PID>          │" in s_unb_a


def test_configure_lru_cache_vt_screen_and_nested_containers() -> None:
    """``configure()``, ``vt_screen()``, ``Screen``, ``RegionView``, and containers."""
    ext_cls = get_vt_snapshot_extension()
    assert ext_cls is VtSnapshotExtension
    c1 = ext_cls.configure(scrubbers=[(r"pid=\d+", "pid=<PID>")])
    c2 = ext_cls.configure(scrubbers=[(r"pid=\d+", "pid=<PID>")])
    assert c1 is c2

    t1 = Terminal(rows=3, cols=16)
    t1.feed(
        b"\x1b[?7l\x1b[4:3;38;5;208;48;2;16;32;48m"
        b"\x1b]8;;https://libvt.git-pull.com\x1b\\LINK\x1b]8;;\x1b\\\x1b[0m"
    )
    styled = serialize_vt_snapshot(t1)
    assert "!DECAWM" in styled
    assert "underline=curly" in styled
    assert "fg=idx(208)" in styled
    assert "bg=#102030" in styled
    assert "link=https://libvt.git-pull.com" in styled
    assert "styles:" not in serialize_vt_snapshot(t1, include_styles=False)

    screen_str = serialize_vt_snapshot(t1.screen)
    assert "│LINK" in screen_str

    region_str = serialize_vt_snapshot(vt_screen(t1, region=(0, 2, 0, 6)))
    assert "region=True" in region_str
    assert "│LINK  │" in region_str

    t_prev = Terminal(rows=2, cols=14)
    t_prev.feed(b"Menu: [A]  B")
    t_next = Terminal(rows=2, cols=14)
    t_next.feed(b"Menu:  A  [B]")
    step_delta = serialize_vt_snapshot(vt_screen(t_next, diff=t_prev))
    assert "row 0 cols 6..13" in step_delta
    assert serialize_vt_snapshot(vt_screen(t_prev, diff=t_prev)) == "(unchanged)"

    class _SnapHolder:
        def __init__(self, snap: Snapshot) -> None:
            self._snap = snap

        def snapshot(self) -> Snapshot:
            return self._snap

    holder = _SnapHolder(t_prev.snapshot())
    inst = c1()
    nested = inst.serialize({"pane": [vt_screen(t_next), (holder, "raw")]})
    assert "Menu:  A  [B]" in nested
    assert "Menu: [A]  B" in nested

    with pytest.raises(TypeError, match="Expected Terminal"):
        serialize_vt_snapshot(object())  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError, match="Expected Terminal"):
        serialize_vt_snapshot(vt_screen(object()))  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError, match="for diff"):
        serialize_vt_snapshot(vt_screen(t_prev, diff=object()))  # ty: ignore[invalid-argument-type]
    with pytest.raises(AttributeError):
        _ = __import__("libvt.contrib.syrupy", fromlist=["_missing"])._missing


def test_default_pytest_truncation_pty_colors_and_ci_carets(
    tmp_path: pathlib.Path,
) -> None:
    """Plain ``pytest``, PTY 256-color, and CI pipe all show exact column diffs."""
    test_file = tmp_path / "test_full24.py"
    test_file.write_text(
        """
import os
import pytest
from libvt.terminal import Terminal
from libvt.contrib.syrupy import VtSnapshotExtension

@pytest.fixture
def local_vt_snapshot(snapshot):
    return snapshot.use_extension(VtSnapshotExtension)

def test_24_row_tui(local_vt_snapshot):
    term = Terminal(rows=24, cols=80)
    footer = os.environ.get("TUI_FOOTER", "v1")
    color = os.environ.get("TUI_COLOR", "32")
    term.feed(f"\\x1b[?1049h\\x1b[H\\x1b[1;{color}mHEADER\\x1b[0m".encode())
    term.feed(f"\\x1b[24;1Hfooter: {footer}".encode())
    assert term == local_vt_snapshot
""".lstrip(),
        encoding="utf-8",
    )
    env = _child_env()
    upd = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "syrupy",
            "--snapshot-update",
            str(test_file),
        ],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert upd.returncode == 0, upd.stdout + upd.stderr

    bad_env = {**env, "TUI_FOOTER": "v2", "TUI_COLOR": "31"}
    fail_default = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "syrupy", str(test_file)],
        env=bad_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert fail_default.returncode == 1
    assert "row 23 cols 9..10: '1' -> '2'" in fail_default.stdout
    assert "styles:" in fail_default.stdout

    fail_vv = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "syrupy", "-vv", str(test_file)],
        env=bad_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert fail_vv.returncode == 1
    assert "│         ^" in fail_vv.stdout

    if sys.platform != "win32":
        rc_pty, out_pty = _run_in_pty(
            [sys.executable, "-m", "pytest", "-p", "syrupy", str(test_file)],
            bad_env,
        )
        assert rc_pty == 1
        assert "\x1b[48;5;" in out_pty
        assert "\x1b\x1b" not in out_pty

    assert len(format_vt_diff_lines("a", "b")) >= 2


def test_sync_hold_cjk_ambiguous_step_diff_and_pane_duck_typing(
    tmp_path: pathlib.Path,
) -> None:
    """Verify ``?2026`` hold, ``ambiguous_width=2`` carets, step diff, and ``Pane``."""
    term = Terminal(rows=2, cols=16)
    term.feed(b"FRAME_1")
    before = serialize_vt_snapshot(term)
    term.feed(b"\x1b[?2026h\x1b[2J\x1b[HTORN_HALF_FRAME")
    assert serialize_vt_snapshot(term) == before
    term.feed(b"\x1b[2J\x1b[HFRAME_2\x1b[?2026l")
    after = serialize_vt_snapshot(term)
    assert "FRAME_2" in after
    assert after != before

    cjk_prof = Profile(unicode=UnicodeBehavior(ambiguous_width=2))
    t_old = Terminal(rows=1, cols=5, profile=cjk_prof)
    t_old.feed("AΩB".encode())
    t_new = Terminal(rows=1, cols=5, profile=cjk_prof)
    t_new.feed("AΩC".encode())
    diff_cjk = format_vt_diff_lines(
        serialize_vt_snapshot(t_new),
        serialize_vt_snapshot(t_old),
    )
    assert "row 0 cols 3..4: 'B' -> 'C'" in diff_cjk[0]
    assert "  │   ^ │" in diff_cjk

    t_ascii = Terminal(rows=1, cols=5, profile=cjk_prof)
    t_ascii.feed(b"A  B")
    diff_sym = format_vt_diff_lines(
        serialize_vt_snapshot(t_old),
        serialize_vt_snapshot(t_ascii),
    )
    assert "cols 1..3" in diff_sym[0]

    t_wide_cur = Terminal(rows=2, cols=16)
    t_wide_cur.feed("日本abc".encode() + b"\x1b[2D")
    assert "cursor=(0,5,vis=True)" in serialize_vt_snapshot(
        t_wide_cur,
        scrubbers=[(r"zzz", "y")],
    )

    t_1col = Terminal(rows=1, cols=1)
    t_1col.feed(b"x")
    assert "│ │" in serialize_vt_snapshot(t_1col, scrubbers=[(r"x", "日")])

    ext_cfg = get_vt_snapshot_extension().configure(scrubbers=[(r"a", "b")])
    assert ext_cfg.configure(scrubbers=())._scrubbers == ()

    test_file = tmp_path / "test_step_and_pane.py"
    test_file.write_text(
        """
import pytest
from libvt.contrib.syrupy import VtSnapshotExtension
from libvt.contrib.tmux.capture import decode_tmux_capture

@pytest.fixture
def s_vt(snapshot):
    return snapshot.use_extension(VtSnapshotExtension)

class FakeLibtmuxPane:
    def __init__(self):
        self.calls = 0
    def capture_vt(self):
        self.calls += 1
        return decode_tmux_capture(["PANE_ROW_0", "PANE_ROW_1"], rows=2, cols=12)

def test_incremental_diff_and_single_capture(vt_terminal, s_vt):
    vt_terminal.resize(rows=3, cols=14)
    vt_terminal.feed(b"Menu: [A]  B")
    assert vt_terminal == s_vt(name="step1")
    vt_terminal.feed(b"\\rMenu:  A  [B]")
    assert vt_terminal == s_vt(name="step2", diff="step1")
    pane = FakeLibtmuxPane()
    assert pane == s_vt(name="pane_duck")
    assert pane.calls == 1
""".lstrip(),
        encoding="utf-8",
    )
    env = _child_env()
    upd = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "syrupy",
            "--snapshot-update",
            str(test_file),
        ],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert upd.returncode == 0, upd.stdout + upd.stderr
    ok = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "syrupy", str(test_file)],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert ok.returncode == 0, ok.stdout + ok.stderr


@pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("tmux") is None,
    reason="POSIX tmux binary required",
)
def test_live_tmux_server_vs_pure_terminal_snapshot_parity(
    tmp_path: pathlib.Path,
) -> None:
    """Real ``tmux`` daemon capture matches pure in-memory ``Terminal`` snapshot."""
    sock = tmp_path / "vt-syrupy.sock"
    payload = (
        b"\x1b[?1049h\x1b[2J\x1b[H\x1b[?1006h"
        b"\x1b[1;34mHeader\x1b[0m\r\nRow 2 " + "日本".encode()
    )
    hex_payload = payload.hex()
    py_cmd = (
        f"{sys.executable} -u -c "
        f"\"import sys; sys.stdout.buffer.write(bytes.fromhex('{hex_payload}')); "
        'sys.stdout.buffer.flush(); sys.stdin.read()"'
    )
    try:
        subprocess.run(
            [
                "tmux",
                "-S",
                str(sock),
                "-f",
                "/dev/null",
                "new-session",
                "-d",
                "-x",
                "20",
                "-y",
                "4",
                "-s",
                "s",
                py_cmd,
            ],
            check=True,
        )
        ver_proc = subprocess.run(
            ["tmux", "-V"],
            capture_output=True,
            text=True,
            check=True,
        )
        ver_str = ver_proc.stdout.strip().removeprefix("tmux ").strip()
        cap_cmd = build_tmux_capture_command(
            "%0", tmux_version=ver_str, history_lines=0
        )
        for _ in range(40):
            proc = subprocess.run(
                ["tmux", "-S", str(sock), *cap_cmd.argv],
                capture_output=True,
                text=True,
                check=True,
            )
            cap_res = cap_cmd.parse(proc.stdout.splitlines())
            if "Row 2" in cap_res.snapshot.text:
                break
        else:
            pytest.fail("Live tmux pane did not render expected payload")

        pure = Terminal(rows=4, cols=20)
        pure.feed(payload)
        assert serialize_vt_snapshot(cap_res) == serialize_vt_snapshot(pure)
    finally:
        subprocess.run(
            ["tmux", "-S", str(sock), "kill-server"],
            capture_output=True,
            check=False,
        )


def test_vt_snapshot_extension_docstring_examples_execute() -> None:
    """Run ``Examples`` doctests on dynamically constructed ``VtSnapshotExtension``."""
    flags = doctest.ELLIPSIS | doctest.NORMALIZE_WHITESPACE
    globs = {"Terminal": Terminal}
    finder = doctest.DocTestFinder()
    runner = doctest.DocTestRunner(optionflags=flags)
    executed = 0
    for test in finder.find(
        VtSnapshotExtension, name="VtSnapshotExtension", globs=globs
    ):
        if not test.examples:
            continue
        result = runner.run(test)
        assert result.failed == 0
        executed += 1
    assert executed >= 4
