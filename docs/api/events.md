# `libvt.events`

```{eval-rst}
.. automodule:: libvt.events
   :members:
   :no-private-members:
   :exclude-members: KnownEvent

.. py:type:: KnownEvent
   :module: libvt.events
   :canonical: Bell | TitleChanged | WorkingDirectoryChanged | ClipboardWrite | ClipboardReadRequested | PromptMark | ShellCommandReported | ShellPropertyChanged | ProgramStatusChanged | RenderHoldChanged | ColorSchemeQueried | InBandResize | SixelGraphic | KittyGraphic | ScreenErased | Passthrough | Notification | UnhandledSequence

   Closed union of built-in core :class:`~libvt.events.Event` subclasses for
   callers opting into static ``typing.assert_never`` exhaustiveness checks.
```
