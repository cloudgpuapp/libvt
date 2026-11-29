# `libvt.config`

```{eval-rst}
.. automodule:: libvt.config
   :members:
   :no-private-members:
   :exclude-members: AmbiguousWidth, Charset, SixelErasePolicy

.. py:type:: AmbiguousWidth
   :module: libvt.config
   :canonical: typing.Literal[1, 2]

   Rendered column width for Unicode East Asian Ambiguous (``EA=A``) characters.

.. py:type:: Charset
   :module: libvt.config
   :canonical: typing.Literal['B', '0', 'A', 'U']

   Supported ``G0``–``G3`` character-set designators (US-ASCII, DEC Special,
   UK, IBM PC / CP437).

.. py:type:: SixelErasePolicy
   :module: libvt.config
   :canonical: typing.Literal['cell_mask', 'whole_image']

   ``SIXEL`` cell-overwrite and rectangular-erase clipping policy.
```
