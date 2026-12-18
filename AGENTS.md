# frc contributor guide

`frc` is a standard-library Python client for the FreeCADMCP XML-RPC addon.
Read `docs/adr/` before changing behaviour.

## Decisions

- Record significant decisions before implementation under `docs/adr/` as
  `YYYY-MM-DD-<slug>.md`, titled `# ADR YYYY-MM-DD：<decision>`. Include the
  problem, decision, and trade-offs.
- Never maintain document lists or inventories. Discover material from the
  current tree with `fd -e md` or `rg -n '^# ADR ' docs/adr`.
- Preserve accepted decisions. For a replacement, add a new record and mark
  the old one `状态：已被 [ADR ...](<file>) 取代。`.

## Development

```sh
uv sync
uv run pytest
uv build
```

- Keep runtime dependencies empty. The client never imports FreeCAD. Keep
  reusable host scripts under `frc/snippets/` and examples in `frc/skills/frc/`.
- Library modules raise `frc.errors` exceptions; only `frc.output` prints
  command results. Never resend a modifying call on a lost reply.
- Use temporary directories and loopback fakes in tests. Mutation-check new
  tests by breaking the implementation, checking for failure, then restoring it.
  Keep live probes outside the suite. Clean up ignored `.scratch/` after use.
- Keep checks proportional to real failure modes. Avoid blanket exceptions,
  silent fallbacks and redundant validation of our own snippets.
- Update the README and bundled skill with command or output changes. Use
  synthetic examples; never commit local paths, credentials or host details.
- Make atomic commits with short English conventional-commit messages.
  Only push, tag or publish when requested.