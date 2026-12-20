# jouleon (Python)

Python bindings for Jouleon. Every Jouleon tool – the same tools the built-in AI assistant and
the MCP server use, defined once in `jouleon_ai::tools` – is callable from Python. The package
computes nothing itself; it converts arguments and results between Python objects and JSON.

Units are those of the tool schemas: SI (V, A, W, Ω, H, F, J, s, Hz, K/W, S/m), temperatures in
°C. Result keys carry unit suffixes (`total_w`, `t_j_c`, `r_ohm`).

## Install

Needs Rust (see [docs/development.md](https://github.com/jouleon/jouleon/blob/main/docs/development.md)) and Python ≥ 3.15. The wheel is built against the stable
ABI (`abi3-py315`), so one wheel works for every CPython ≥ 3.15.

In a checkout of this repository:

```bash
python -m venv .venv && source .venv/bin/activate
pip install maturin pytest

maturin develop --release     # build and install into the active venv (editable)
pytest                        # run the tests in tests/
pytest examples               # run the tests of the example scripts

maturin build --release       # or build a wheel into target/wheels/
pip install target/wheels/jouleon-*.whl
```

`maturin develop` without `--release` builds faster but runs the FEM tools (`field2d_*`) much
slower.

## Example

```python
import jouleon

# Every tool: name, description (with units) and JSON Schema of its arguments.
for t in jouleon.tools():
    print(t["name"])

# One function per tool, keyword arguments as in the schema.
r = jouleon.buck_losses(
    v_in=48, v_out=12, i_out=20, i_ripple=4, f_sw=200e3,
    high_side="example-si-100v", low_side="example-si-100v",
    t_ambient=40, r_th_case_ambient=2.0,
)
print(r["total_w"], r["high_side"]["t_j_c"])   # W, °C

# The same by name, with a dict and/or keywords.
r = jouleon.call("buck_losses", {"v_in": 48, "v_out": 12}, i_out=20, f_sw=200e3,
                 high_side="example-si-100v", low_side="example-si-100v",
                 r_th_case_ambient=2.0)

help(jouleon.field2d_current_flow)   # description + argument summary

try:
    jouleon.buck_losses(v_out=12)
except jouleon.ToolError as e:      # subclass of ValueError, carries the tool's message
    print(e)                         # missing number: v_in
```

More examples: a switching-frequency sweep, a project loss table and a Claude API tool-use
loop in [examples](examples/).

## API

| Name | What |
|------|------|
| `jouleon.tools()` | list of dicts `name`, `description`, `input_schema`, in the order of `jouleon_ai::tools::specs()` |
| `jouleon.call(name, args_dict=None, **kwargs)` | runs `jouleon_ai::tools::call(name, args)` and returns its JSON result as dict/list |
| `jouleon.<tool>(args_dict=None, **kwargs)` | generated at import for every spec; unknown keywords raise `TypeError` |
| `jouleon.ToolError` | raised on tool errors (unknown tool, invalid input, thermal runaway, …) |
| `jouleon.__version__` | crate version |

Arguments must be JSON-like: `dict` (str keys), `list`/`tuple`, `str`, `int`, `float` (finite),
`bool`, `None`, or number-like objects with `__index__` / `__float__` (e.g. NumPy scalars).
New tools in `jouleon-ai` appear here automatically.

## Versions and wheels

The crate `jouleon-py` follows SemVer in this repository ([CHANGELOG.md](CHANGELOG.md); release-plz
sets the tags). The wheels of a Jouleon release are built in the umbrella repo
[jouleon/jouleon](https://github.com/jouleon/jouleon) at the tag of this repo that it pins.

## Development

`scripts/check.sh` runs the same checks as CI (fmt, clippy, wheel build, pytest on `tests/` and
`examples/`). The reference cases and example projects the tests use are copies from the umbrella
repo in `tests/shared/`. Rules for contributors and coding agents: [AGENTS.md](AGENTS.md) and the
repository-wide [AGENTS.md](https://github.com/jouleon/jouleon/blob/main/AGENTS.md) of the
umbrella repo. To work across several Jouleon repos at once, use `scripts/workspace.sh` there.

## Licence

AGPL-3.0-or-later, with a commercial licence available; see [LICENSING.md](LICENSING.md).
