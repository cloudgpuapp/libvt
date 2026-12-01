# `libvt.contrib.tmux`

```{eval-rst}
.. py:module:: libvt.contrib

.. automodule:: libvt.contrib.tmux
   :no-members:
```

## `libvt.contrib.tmux.profile`

```{eval-rst}
.. automodule:: libvt.contrib.tmux.profile
   :members:
   :no-private-members:
```

## `libvt.contrib.tmux.capture`

```{eval-rst}
.. automodule:: libvt.contrib.tmux.capture
   :members:
   :no-private-members:
   :exclude-members: CaptureInput

.. py:type:: CaptureInput
   :module: libvt.contrib.tmux.capture
   :canonical: str | bytes | bytearray | collections.abc.Sequence[str]

   Accepted input representation for ``tmux capture-pane`` lines or raw text.
```

## `libvt.contrib.tmux.window`

```{eval-rst}
.. automodule:: libvt.contrib.tmux.window
   :members:
   :no-private-members:
   :exclude-members: TmuxPaneSource

.. py:type:: TmuxPaneSource
   :module: libvt.contrib.tmux.window
   :canonical: Snapshot | Screen | Terminal | TmuxCaptureResult | object

   Accepted per-pane state source for :func:`~libvt.contrib.tmux.window.composite_tmux_window`.
```

## `libvt.contrib.tmux.control`

```{eval-rst}
.. automodule:: libvt.contrib.tmux.control
   :members:
   :no-private-members:
   :exclude-members: TmuxControlEvent

.. py:type:: TmuxControlEvent
   :module: libvt.contrib.tmux.control
   :canonical: TmuxCommandBlock | TmuxOutput | TmuxExtendedOutput | TmuxPause | TmuxContinue | TmuxLayoutChange | TmuxSubscriptionChanged | TmuxExit | TmuxNotification

   Union of typed events emitted by :meth:`~libvt.contrib.tmux.control.TmuxControlParser.feed`.
```
