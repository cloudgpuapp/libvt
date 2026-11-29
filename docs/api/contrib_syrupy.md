# `libvt.contrib.syrupy`

Optional [syrupy](https://syrupy-project.github.io/syrupy/) `.ambr` snapshot
serializer and extension for boxed terminal screens, `SGR` style spans, and
`OSC 8` hyperlinks. Install with the `syrupy` extra:

```console
$ uv add --dev "libvt[syrupy]>=0.0.1a3,<0.1"
```

```python
>>> import libvt
>>> from libvt.contrib.syrupy import serialize_vt_snapshot, vt_screen
>>> term = libvt.Terminal(rows=2, cols=18)
>>> term.feed(b"\x1b[1;32mOK\x1b[0m  port=54192\r\nready")
>>> print(serialize_vt_snapshot(vt_screen(term, scrubbers=[(r"port=\d+", "port=<PORT>")])))
size=18x2 cursor=(1,5,vis=True) alt=False modes=[]
┌──────────────────┐
│OK  port=<PORT>   │
│ready             │
└──────────────────┘
styles:
  r0[0..2]: bold fg=green
```

See {doc}`../topics/testing-and-snapshots` for choosing between immutable
{class}`~libvt.terminal.Snapshot` objects, inline
{func}`~libvt.testing.assert_screen_box` checks, and `.ambr` snapshots (including
2D border-preserving scrubbers, region slices, and `diff=` step deltas).

```{eval-rst}
.. automodule:: libvt.contrib.syrupy
   :members:
   :no-private-members:
   :exclude-members: ScrubberSpec, VtTarget

.. py:type:: ScrubberSpec
   :module: libvt.contrib.syrupy
   :canonical: tuple[str | re.Pattern[str], str]

   Regex ``(pattern, replacement)`` pair accepted by :func:`~libvt.contrib.syrupy.serialize_vt_snapshot`, :func:`~libvt.contrib.syrupy.vt_screen`, and :meth:`~libvt.contrib.syrupy.VtSnapshotExtension.configure`.

.. py:type:: VtTarget
   :module: libvt.contrib.syrupy
   :canonical: Terminal | Snapshot | Screen | RegionView | TmuxCaptureResult | Mapping[str, VtTarget] | Sequence[VtTarget]

   Terminal, snapshot, screen, region slice, ``tmux`` capture result, or duck-typed pane wrapper (``.terminal``, ``.snapshot()``, or ``.capture_vt()``) accepted by :func:`~libvt.contrib.syrupy.vt_screen` and :func:`~libvt.contrib.syrupy.serialize_vt_snapshot`.
```
