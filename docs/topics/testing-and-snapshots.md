(topics-testing-and-snapshots)=

# Testing & Snapshots

`libvt` separates screen inspection into three layers so tests only take on the
machinery a check needs:

1. **Immutable snapshots** ({meth}`~libvt.terminal.Terminal.snapshot`,
   {attr}`~libvt.terminal.Terminal.committed`, and
   {meth}`~libvt.terminal.Snapshot.viewport`) for reading cells, styles, and
   scrollback in plain Python with no extra packages.
2. **Inline screen assertions** ({func}`~libvt.testing.assert_screen` and
   {func}`~libvt.testing.assert_screen_box`) when the expected output fits in a
   few lines inside the test function.
3. **Golden `.ambr` snapshots** ({mod}`libvt.contrib.syrupy` with
   [syrupy](https://syrupy-project.github.io/syrupy/), installed via
   `libvt[syrupy]`) when testing multi-row TUIs, `SGR` color themes, dynamic
   process IDs, step-by-step redraws, or multi-pane `tmux` layouts.

Stop at the earliest layer that expresses what your test checks.

## Immutable snapshots and scrollback viewports

{attr}`term.committed <libvt.terminal.Terminal.committed>` returns an immutable
{class}`~libvt.terminal.Snapshot` of the last completed frame (holding steady
while DEC mode `?2026` synchronized output is open), whereas
{meth}`term.snapshot() <libvt.terminal.Terminal.snapshot>` captures the live
in-progress buffer immediately.

Snapshots retain scrollback alongside the active viewport:
{meth}`Snapshot.viewport <libvt.terminal.Snapshot.viewport>` pages `offset`
lines backward into scrollback without mutating the live terminal, and
{attr}`~libvt.terminal.Snapshot.display_lines` pads each row to full column
width with trailing spaces:

```python
>>> import libvt
>>> term = libvt.Terminal(rows=2, cols=12)
>>> term.feed(b"step 1\r\nstep 2\r\n\x1b[1;32mstep 3\x1b[0m")
>>> snap = term.committed
>>> snap.lines
('step 2', 'step 3')
>>> snap[1, 0].style.bold, snap[1, 0].style.fg
(True, <AnsiColor.GREEN: 2>)
>>> older = snap.viewport(offset=1)
>>> older.display_lines
('step 1      ', 'step 2      ')
```

## Inline assertions and `FlightRecorder` diagnostics

When expected text is short and style spans do not matter, keep expectations
inline with {func}`~libvt.testing.assert_screen` or
{func}`~libvt.testing.assert_screen_box`. Attaching a
{class}`~libvt.terminal.FlightRecorder` appends a disassembled trace of recent
VT sequences to {exc}`~libvt.exc.ScreenAssertionError` when an assertion fails:

```python
>>> from libvt.exc import ScreenAssertionError
>>> from libvt.terminal import FlightRecorder, Terminal
>>> from libvt.testing import assert_screen_box
>>> rec = FlightRecorder()
>>> term = Terminal(rows=2, cols=10, recorder=rec)
>>> term.feed(b"\x1b[1;31mERR\x1b[0m: disk\r\nretry?")
>>> assert_screen_box(
...     term,
...     """
...     ┌──────────┐
...     │ERR: disk │
...     │retry?    │
...     └──────────┘
...     """,
...     cursor=(1, 6),
... )
>>> try:
...     assert_screen_box(term, "┌──────────┐\n│OK        │\n│retry?    │\n└──────────┘")
... except ScreenAssertionError as err:
...     "Flight Recorder:" in str(err)
True
```

## Golden `.ambr` snapshots

Install the optional `syrupy` extra for golden-file testing:

```console
$ uv add --dev "libvt[syrupy]>=0.0.1a3,<0.1"
```

Raw ANSI strings inside `.ambr` files are hard to review and corrupt `syrupy`'s
character-level diff highlighter when `ESC` bytes split across background color
spans. {mod}`libvt.contrib.syrupy` serializes terminals, snapshots,
{class}`~libvt.screen.Screen` grids, {meth}`~libvt.screen.Screen.region`
slices, {class}`~libvt.contrib.tmux.capture.TmuxCaptureResult` bundles, and
duck-typed pane objects into three plain-text sections:

1. A canonical metadata header (`size`, `cursor`, `alt`, non-default `modes`).
2. A column-exact Unicode `┌──┐` viewport box read from
   {attr}`~libvt.terminal.Terminal.committed`.
3. Run-length `styles:` spans recording `SGR` attributes, 16/256/RGB colors,
   underline colors, and `OSC 8` hyperlinks.

```python
>>> from libvt.contrib.syrupy import serialize_vt_snapshot
>>> term = libvt.Terminal(rows=2, cols=20)
>>> term.feed(
...     b"\x1b]8;;https://example.com\x07\x1b[4;34mdocs\x1b[0m\x1b]8;;\x07  "
...     b"\x1b[38;2;255;140;0mWARN\x1b[0m"
... )
>>> print(serialize_vt_snapshot(term))
size=20x2 cursor=(0,10,vis=True) alt=False modes=[]
┌────────────────────┐
│docs  WARN          │
│                    │
└────────────────────┘
styles:
  r0[0..4]: underline fg=blue link=https://example.com
  r0[6..10]: fg=#ff8c00
```

### Scrubbing dynamic values without breaking box borders

Naive string replacement shifts right-hand `│` borders whenever a PID, port, or
duration changes character length. {func}`~libvt.contrib.syrupy.vt_screen`
adapts scrubbing to the active screen regime:

- **Fixed-row 2D screens (`alt=True` or `!DECAWM`)**: absorbs width deltas
  between a matched token and its replacement into adjacent whitespace slack
  inside the same `│`-delimited cell before shifting right-hand dividers.
- **Primary autowrap streams (`alt=False`, `DECAWM`)**: coalesces contiguous
  soft-wrapped row chains before regex matching and re-wraps to terminal width
  without pulling cleared scrollback (`CSI 2 J` / `Ctrl-L`) back onscreen.

```python
>>> from libvt.contrib.syrupy import serialize_vt_snapshot, vt_screen
>>> tui = libvt.Terminal(rows=3, cols=24)
>>> tui.feed(
...     "\x1b[?1049h\x1b[H"
...     "┌──────────────────────┐\r\n"
...     "│ worker  pid=9     OK │\r\n"
...     "└──────────────────────┘".encode()
... )
>>> tui_wide_pid = libvt.Terminal(rows=3, cols=24)
>>> tui_wide_pid.feed(
...     "\x1b[?1049h\x1b[H"
...     "┌──────────────────────┐\r\n"
...     "│ worker  pid=48291 OK │\r\n"
...     "└──────────────────────┘".encode()
... )
>>> scrub = [(r"pid=\d+", "pid=<PID>")]
>>> serialize_vt_snapshot(vt_screen(tui, scrubbers=scrub)) == serialize_vt_snapshot(
...     vt_screen(tui_wide_pid, scrubbers=scrub)
... )
True
```

### Region slices and step-by-step TUI deltas

Pass `region=(start_row, end_row, start_col, end_col)` to snapshot one toolbar
or modal, or pass `diff=previous_state` to record only the header, row, and
style transitions between two steps of an interactive session:

```python
>>> from libvt.contrib.syrupy import serialize_vt_snapshot, vt_screen
>>> step1 = libvt.Terminal(rows=2, cols=16)
>>> step1.feed(b"[x] api   [ ] db\r\n1 selected")
>>> snap1 = step1.committed
>>> step1.feed(b"\x1b[1;11H[x]\r\n2 selected")
>>> print(serialize_vt_snapshot(vt_screen(step1, diff=snap1)))
row 0 cols 11..12: ' ' -> 'x'
row 1 cols 0..1: '1' -> '2'
  size=16x2 cursor=(1,10,vis=True) alt=False modes=[]
  ┌────────────────┐
- │[x] api   [ ] db│
+ │[x] api   [x] db│
  │           ^    │
- │1 selected      │
+ │2 selected      │
  │^               │
  └────────────────┘
```

### Failure diffs in local terminals and CI logs

When a snapshot fails in `pytest`,
{class}`~libvt.contrib.syrupy.VtSnapshotExtension` leads with compact
`header:`, `row R cols C0..C1:`, and `styles:` summaries so standard `pytest`
output shows the changed cell without `-vv`. On interactive TTYs it highlights
changed spans with 256-color backgrounds; on piped CI logs it emits
column-aligned `?   ^^^` carets via
{func}`~libvt.contrib.syrupy.format_vt_diff_lines`:

```python
>>> from libvt.contrib.syrupy import format_vt_diff_lines, serialize_vt_snapshot
>>> expected = libvt.Terminal(rows=1, cols=12)
>>> expected.feed(b"\x1b[32mBUILD PASS\x1b[0m")
>>> received = libvt.Terminal(rows=1, cols=12)
>>> received.feed(b"\x1b[31mBUILD FAIL\x1b[0m")
>>> diff = format_vt_diff_lines(
...     serialize_vt_snapshot(received),
...     serialize_vt_snapshot(expected),
... )
>>> print("\n".join(diff[:3]))
row 0 cols 6..10: 'PASS' -> 'FAIL'
styles: ['  r0[0..10]: fg=green'] -> ['  r0[0..10]: fg=red']
  size=12x1 cursor=(0,10,vis=True) alt=False modes=[]
```

### Project-wide scrubbers

To share scrubbers across every test in a repository, build a memoized subclass
with
{meth}`VtSnapshotExtension.configure <libvt.contrib.syrupy.VtSnapshotExtension.configure>`
and bind it with `snapshot.use_extension(...)` inside a `conftest.py` fixture:

```python
>>> from libvt.contrib.syrupy import VtSnapshotExtension
>>> AppVtSnapshot = VtSnapshotExtension.configure(
...     scrubbers=[
...         (r"pid=\d+", "pid=<PID>"),
...         (r"\b\d+\.\d+s\b", "<DUR>"),
...     ],
... )
>>> term = libvt.Terminal(rows=1, cols=26)
>>> term.feed(b"pid=812 done in 0.42s")
>>> print(AppVtSnapshot().serialize(term))
size=26x1 cursor=(0,23,vis=True) alt=False modes=[]
┌──────────────────────────┐
│pid=<PID> done in <DUR>   │
└──────────────────────────┘
```
