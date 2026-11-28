# jouleon-py – agent notes

Owner role: `interfaces` · Full instructions: [docs/agents/implementation/interfaces.md](../../docs/agents/implementation/interfaces.md)

- PyO3 + maturin, abi3-py315. Function names and units mirror the AI tools.
- Mixed layout: native module `jouleon._jouleon` (`src/lib.rs`: `tools()`, `call()`, JSON <->
  Python conversion only) and `python/jouleon/__init__.py`, which generates one function per
  `jouleon_ai::tools::specs()` entry at import. Never hand-write a per-tool binding here.
- Tests: `maturin develop && pytest` in this folder (`tests/`, expected values from
  `tests/reference/**/case.json`).
- Not a default workspace member: check with `cargo clippy -p jouleon-py -- -D warnings`.

Repository-wide rules: [AGENTS.md](../../AGENTS.md).
