(quickstart)=

# Quickstart

## Requirements

- Python >= 3.12 (CPython and PyPy)
- No runtime dependencies

## Installation

```console
$ uv add "libvt>=0.0.1a3,<0.1"
```

```console
$ pip install "libvt>=0.0.1a3,<0.1"
```

Optional test extras add `vt_*` fixtures (`libvt[pytest]`) or `.ambr` snapshot
support for `syrupy` (`libvt[syrupy]`):

```console
$ uv add --dev "libvt[syrupy]>=0.0.1a3,<0.1"
```

`libvt` is in pre-alpha (`0.0.1a3`); pin `libvt>=0.0.1a3,<0.1` while the
package is pre-1.0.

## Reading screen state

{class}`libvt.Terminal <libvt.terminal.Terminal>` uses keyword-only
`(rows, cols)` dimensions and zero-based `(row, col)` indexing across cells,
rows, and 2D slices. Each call to
{meth}`~libvt.terminal.Terminal.feed` updates the screen and buffers any
terminal query replies for
{meth}`~libvt.terminal.Terminal.drain_replies`:

```python
>>> import libvt
>>> term = libvt.Terminal(rows=4, cols=20)
>>> term.feed(b"\x1b(0lqqqk\x1b(B\r\n\x1b[4:3;38:2::40:180:160mwave\x1b[0m\x1b[6n")
>>> term.lines[:2]
('┌───┐', 'wave')
>>> term[1, 0].style.underline
<UnderlineStyle.CURLY: 3>
>>> term.drain_replies()
b'\x1b[2;5R'
```

## Immutable snapshots and scrollback viewports

{meth}`term.snapshot() <libvt.terminal.Terminal.snapshot>` captures an immutable
{class}`~libvt.terminal.Snapshot` of the current screen and scrollback, while
{attr}`term.committed <libvt.terminal.Terminal.committed>` holds the last
completed frame while DEC mode `?2026` synchronized output is active.
{meth}`Snapshot.viewport <libvt.terminal.Snapshot.viewport>` pages backward into
scrollback without mutating the terminal, and
{attr}`~libvt.terminal.Snapshot.display_lines` pads rows to full column width:

```python
>>> import libvt
>>> term = libvt.Terminal(rows=2, cols=10)
>>> term.feed(b"line 1\r\nline 2\r\nline 3")
>>> snap = term.committed
>>> snap.lines
('line 2', 'line 3')
>>> snap.viewport(offset=1).display_lines
('line 1    ', 'line 2    ')
```

## Rendering, stripping, and explaining

{func}`libvt.render <libvt.terminal.render>` returns screen text after
processing terminal output. {func}`libvt.strip <libvt.terminal.strip>` removes
control sequences without applying cursor movements.
{func}`libvt.codec.explain` identifies the sequences in a byte stream:

```python
>>> import libvt
>>> from libvt.codec import explain
>>> libvt.render(b"\x1b[32mok\x1b[0m\r\nnext", rows=3, cols=10)
'ok\nnext'
>>> libvt.strip(b"\x1b[1mbold\x1b[0m plain")
'bold plain'
>>> [s.mnemonic for s in explain(b"\x1b[1;31mhi\x1b[0m")]
['SGR', 'TEXT', 'SGR']
```

## Encoding input

{meth}`libvt.Terminal.encode <libvt.terminal.Terminal.encode>` encodes keyboard,
mouse, focus, and paste events ({class}`libvt.input.KeyEvent`,
{class}`libvt.input.MouseEvent`, {class}`libvt.input.FocusEvent`, and
{class}`libvt.input.PasteEvent`) according to active terminal modes (see
{doc}`topics/protocols-and-input` for paste validation options):

```python
>>> from libvt.input import KeyEvent, PasteEvent
>>> term = libvt.Terminal(rows=4, cols=20)
>>> term.feed(b"\x1b[>1u\x1b[?2004h")
>>> term.encode(KeyEvent.parse("ctrl+k"))
b'\x1b[107;5u'
>>> term.encode(PasteEvent("line 1\nline 2"))
b'\x1b[200~line 1\nline 2\x1b[201~'
```

## Inline pytest assertions

Most screen checks can stay inline inside the test function.
{func}`libvt.testing.assert_screen` compares visible text and optional cursor
coordinates; {func}`libvt.testing.assert_screen_box` checks column-aligned
`┌──┐` frames and trailing `W` soft-wrap markers, showing expected and actual
screens on failure:

```python
>>> from libvt.testing import assert_screen, assert_screen_box
>>> term = libvt.Terminal(rows=2, cols=8)
>>> term.feed("日本!\r\nok".encode())
>>> assert_screen(term, "日本!\nok", cursor=(1, 2))
>>> assert_screen_box(
...     term,
...     """
...     ┌────────┐
...     │日本!   │
...     │ok      │
...     └────────┘
...     """,
...     cursor=(1, 2),
... )
```

To include recent input bytes and their decoded VT sequences in failure
messages when diagnosing a failing test, pass `recorder=FlightRecorder()` from
{mod}`libvt.terminal` to `Terminal` (the
{func}`~libvt.pytest_plugin.vt_terminal` pytest fixture attaches a
{class}`~libvt.terminal.FlightRecorder` by default).

## Boxed `.ambr` snapshots (`syrupy`)

Reach for {mod}`libvt.contrib.syrupy` (`libvt[syrupy]`) when testing multi-row
TUIs, `SGR` color palettes, hyperlinks, or multi-pane `tmux` captures.
{func}`~libvt.contrib.syrupy.vt_screen` and
{func}`~libvt.contrib.syrupy.serialize_vt_snapshot` render escape-free boxes
with run-length `styles:` spans and regime-aware regex scrubbing:

```python
>>> from libvt.contrib.syrupy import serialize_vt_snapshot, vt_screen
>>> term = libvt.Terminal(rows=2, cols=18)
>>> term.feed(b"\x1b[1;36mAPI\x1b[0m  pid=49102\r\nstatus: ready")
>>> print(serialize_vt_snapshot(vt_screen(term, scrubbers=[(r"pid=\d+", "pid=<PID>")])))
size=18x2 cursor=(1,13,vis=True) alt=False modes=[]
┌──────────────────┐
│API  pid=<PID>    │
│status: ready     │
└──────────────────┘
styles:
  r0[0..3]: bold fg=cyan
```

For region slicing, step-to-step TUI deltas (`diff=`), failure diff formatting,
and shared `conftest.py` scrubbers, see {doc}`topics/testing-and-snapshots`.
