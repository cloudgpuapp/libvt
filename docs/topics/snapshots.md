(topics-snapshots)=

# Snapshots

{class}`libvt.Snapshot <libvt.terminal.Snapshot>` is a core runtime value type
in {mod}`libvt`, not a test-only helper. Because
{class}`~libvt.terminal.Terminal` mutates its rows in place on every
{meth}`~libvt.terminal.Terminal.feed` call, a `Snapshot` freezes the active
viewport, scrollback history, cursor state, terminal modes, semantic prompt
zones, program status, and graphics placements into an immutable object safe to
pass across threads, cache in UI state, or return from multiplexer adapters
such as {func}`~libvt.contrib.tmux.capture.decode_tmux_capture`.

## `term.committed` vs `term.snapshot()`

Choose between two capture points depending on whether the caller wants
completed frames or raw in-flight state:

- {attr}`term.committed <libvt.terminal.Terminal.committed>` returns the last
  completed frame, holding steady while DEC mode `?2026` synchronized output is
  open (`CSI ? 2026 h` … `CSI ? 2026 l`) so UI renderers, observers, and
  automation loops never read half-erased screens.
- {meth}`term.snapshot() <libvt.terminal.Terminal.snapshot>` captures the live
  buffer immediately, even inside an open `?2026` block.

Once captured, neither `Snapshot` changes when later bytes arrive on the
`Terminal`:

```python
>>> import libvt
>>> term = libvt.Terminal(rows=2, cols=16)
>>> term.feed(b"frame 1")
>>> term.feed(b"\x1b[?2026h\x1b[2J\x1b[Hredrawing...")
>>> term.committed.lines
('frame 1', '')
>>> term.snapshot().lines
('redrawing...', '')
>>> term.feed(b"\r\x1b[2Kframe 2\x1b[?2026l")
>>> term.committed.lines
('frame 2', '')
```

## Cells, 2D region slices, and `display_lines`

A `Snapshot` supports the same zero-based `(row, col)` indexing and slicing as
{class}`~libvt.screen.Screen`:

- `snap[row, col]` returns an immutable {class}`~libvt.screen.Cell` (`text`,
  `width_role`, {class}`~libvt.style.Style`, and optional
  {class}`~libvt.style.Hyperlink`).
- `snap[row]` returns a {class}`~libvt.screen.RowView` with contiguous
  {attr}`~libvt.screen.RowView.runs` of identically styled text.
- `snap[r0:r1, c0:c1]` returns a sub-grid {class}`~libvt.screen.RegionView`.
- {attr}`~libvt.terminal.Snapshot.lines` right-trims trailing unwritten blanks,
  whereas {attr}`~libvt.terminal.Snapshot.display_lines` pads every row to full
  column width with spaces (clipping split wide characters cleanly at slice
  edges):

```python
>>> import libvt
>>> term = libvt.Terminal(rows=2, cols=10)
>>> term.feed(b"\x1b[1;32mOK\x1b[0m  done\r\nnext")
>>> snap = term.committed
>>> snap[0, 0].text, snap[0, 0].style.bold, snap[0, 0].style.fg
('O', True, <AnsiColor.GREEN: 2>)
>>> snap.lines
('OK  done', 'next')
>>> snap.display_lines
('OK  done  ', 'next      ')
>>> snap[0:2, 0:4].lines
('OK', 'next')
```

## Stateless scrollback paging (`viewport()`)

Primary-screen snapshots retain frozen scrollback alongside the active
viewport. {meth}`Snapshot.viewport <libvt.terminal.Snapshot.viewport>` returns
a `(rows, cols)` {class}`~libvt.screen.RegionView` shifted `offset` lines
backward into scrollback (clamped to available history) without mutating the
live `Terminal`. When `active_is_alt` is `True` (`?1049h`), `viewport()` stays
isolated to the alternate screen without blending primary scrollback:

```python
>>> import libvt
>>> term = libvt.Terminal(rows=2, cols=12)
>>> term.feed(b"line 1\r\nline 2\r\nline 3\r\nline 4")
>>> snap = term.committed
>>> snap.viewport(offset=0).lines
('line 3', 'line 4')
>>> snap.viewport(offset=2).lines
('line 1', 'line 2')
```

## Metadata, semantic zones, and `to_dict()`

Alongside cell grids, each `Snapshot` records terminal metadata at that
generation — `cursor`, `modes`, `title`, `cwd` (`OSC 7`), `prompt_zones`
(`OSC 133`), `program_status` (`OSC 7501` / `OSC 9;4`), `appearance`, and
`placements` — and exports a deterministic JSON-compatible dictionary via
{meth}`~libvt.terminal.Snapshot.to_dict`:

```python
>>> import libvt
>>> term = libvt.Terminal(rows=2, cols=14)
>>> term.feed(b"\x1b]2;build\x07\x1b]133;A\x07$ \x1b]133;B\x07make\r\n")
>>> snap = term.committed
>>> snap.title, len(snap.prompt_zones)
('build', 2)
>>> payload = snap.to_dict()
>>> payload["title"], payload["lines"][0]
('build', '$ make')
```

For asserting and serializing `Terminal` and `Snapshot` states in automated
test suites, see {doc}`testing`.
