# Public API

## Root Namespace and Submodules

Every module documented under [API Reference](../api/index.md) is public API.

Top-level {mod}`libvt` resolves a focused quickstart surface lazily via
[PEP 562](https://peps.python.org/pep-0562/) (`Appearance`, `Cell`, `Event`,
`LibVtError`, `Limits`, `Policy`, `Profile`, `ProtocolError`, `Screen`,
`Snapshot`, `Style`, `Terminal`, `__version__`, `render`, and `strip`) so
`import libvt` and `pytest11` plugin discovery do not load emulator modules or
Unicode tables until accessed.

Import specialized types and helpers from their owning submodules:

- {mod}`libvt.config` and {mod}`libvt.profiles` — capability groups, security
  policies, resource ceilings, and host terminal presets
- {mod}`libvt.events`, {mod}`libvt.modes`, and {mod}`libvt.style` — structured
  events, ANSI/DEC modes, colors, and hyperlinks
- {mod}`libvt.parser`, {mod}`libvt.screen`, and {mod}`libvt.terminal` —
  streaming VT500 parser, screen grid views, incremental `SyncToken` /
  `ScreenDelta` replicas, and `Formatter`
- {mod}`libvt.input`, {mod}`libvt.aio`, {mod}`libvt.codec`, and
  {mod}`libvt.testing` — mode-aware input encoders, `AsyncSession` transports,
  sequence disassembly, and screen assertions
- {mod}`libvt.contrib.tmux` — decoupled `tmux` inner-pane profiles,
  `capture-pane` decoders, and `-CC` control-mode unescaping

## What Is Internal

Modules prefixed with `_` (such as `libvt._grid` or `libvt._ucd`) are
not public. They may change or be removed without notice between any
release.

## Pre-1.0 Stability Policy

`libvt` is in pre-alpha (`0.0.1a1`) and pre-1.0:

- **Pre-`0.1` releases** (`0.0.x`) and **minor versions** (`0.x` -> `0.y`) may
  include breaking API changes.
- **Patch versions** (`0.x.y` -> `0.x.z`, for `x >= 1`) contain bug fixes only.
- **Pin your dependency**: use `libvt>=0.0.1a1,<0.1` for the `0.0.x` series
  (and `>=0.x,<0.y` once `0.1.0` is released).

Breaking changes are recorded in [changelog](../history.md) and
[migration](../migration.md).

## Deprecation Process

Before removing or changing public API (from `0.1.0` onward):

1. Emit a `DeprecationWarning` for at least one minor release.
2. Document the replacement in [deprecations](deprecations.md) and
   [migration](../migration.md).
3. Remove the deprecated symbol in a subsequent minor release.
