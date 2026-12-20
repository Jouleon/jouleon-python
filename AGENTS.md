# jouleon-py – agent notes

Owner role: `interfaces` · Full instructions: [docs/agents/implementation/interfaces.md](https://github.com/jouleon/jouleon/blob/main/docs/agents/implementation/interfaces.md)

- PyO3 + maturin, abi3-py315. Function names and units mirror the AI tools.
- Mixed layout: native module `jouleon._jouleon` (`src/lib.rs`: `tools()`, `call()`, JSON <->
  Python conversion only) and `python/jouleon/__init__.py`, which generates one function per
  `jouleon_ai::tools::specs()` entry at import. Never hand-write a per-tool binding here.
- Tests: `maturin develop --release && pytest && pytest examples` (`tests/`, expected values from
  the reference cases of the umbrella repo, copied to `tests/shared/`; `scripts/test-data.sh`
  there checks the copies). `scripts/check.sh` runs fmt, clippy, the wheel build and pytest.
- Wheels for releases are built in the umbrella repo jouleon/jouleon (release workflow), at the
  tag of this repo that the umbrella pins.

Repository-wide rules: [AGENTS.md](https://github.com/jouleon/jouleon/blob/main/AGENTS.md).
