"""Jouleon from Python: electro-thermal loss simulation for power electronics.

Every Jouleon tool (the same tools the built-in AI assistant and the MCP server use, defined once
in ``jouleon_ai::tools``) is available here:

* ``jouleon.tools()`` lists them (dicts with ``name``, ``description``, ``input_schema``).
* ``jouleon.call(name, args_dict=None, **kwargs)`` runs one by name.
* ``jouleon.<tool_name>(**kwargs)`` is a generated function per tool, e.g.
  ``jouleon.buck_losses(v_in=48, v_out=12, ...)``. Its ``__doc__`` is the tool description plus a
  summary of the input schema.

Units are those of the tool schemas: SI (V, A, W, Ω, H, F, J, s, Hz, K/W, S/m), temperatures in °C.
Results are plain dicts/lists with unit suffixes in keys (``total_w``, ``t_j_c``).
Tool errors (invalid input, unknown tool, thermal runaway, ...) raise :class:`ToolError`, a
``ValueError`` subclass carrying the tool's message. This package computes nothing itself.
"""

from typing import Any, Callable, Dict, List, Optional

from ._jouleon import ToolError, __version__
from ._jouleon import call as _native_call
from ._jouleon import tools as _native_tools

__all__ = ["ToolError", "__version__", "call", "tools"]


def tools() -> List[Dict[str, Any]]:
    """List every Jouleon tool.

    Returns a list of dicts with keys ``name`` (str), ``description`` (str, states the units) and
    ``input_schema`` (dict, JSON Schema of the keyword arguments), in the order of
    ``jouleon_ai::tools::specs()``.
    """
    return _native_tools()


def _merge(args_dict: Optional[Dict[str, Any]], kwargs: Dict[str, Any]) -> Dict[str, Any]:
    if args_dict is None:
        return dict(kwargs)
    if not isinstance(args_dict, dict):
        raise TypeError(f"args_dict must be a dict, got {type(args_dict).__name__}")
    both = set(args_dict).intersection(kwargs)
    if both:
        raise TypeError(f"argument given both in args_dict and as keyword: {', '.join(sorted(both))}")
    merged = dict(args_dict)
    merged.update(kwargs)
    return merged


def call(name: str, args_dict: Optional[Dict[str, Any]] = None, /, **kwargs: Any) -> Any:
    """Run the Jouleon tool ``name`` and return its JSON result as Python objects.

    Arguments are taken from ``args_dict`` and/or keyword arguments (a key may not appear in
    both). Units follow the tool's input schema, see ``tools()``.

    Raises :class:`ToolError` when the tool fails or ``name`` is unknown, ``TypeError`` or
    ``ValueError`` when an argument cannot be passed as JSON (e.g. NaN).
    """
    return _native_call(name, _merge(args_dict, kwargs))


def _type_label(prop: Dict[str, Any]) -> str:
    t = prop.get("type")
    if isinstance(t, list):
        return " | ".join(str(x) for x in t)
    if t is not None:
        return str(t)
    for key in ("oneOf", "anyOf"):
        if key in prop:
            return " | ".join(_type_label(p) for p in prop[key])
    return "any"


def _doc(spec: Dict[str, Any]) -> str:
    schema = spec.get("input_schema") or {}
    props = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    lines = [spec["description"], ""]
    if not props:
        lines.append("Takes no arguments.")
    else:
        lines.append("Keyword arguments (JSON Schema summary, see jouleon.tools() for the full schema):")
        for key, prop in props.items():
            if key in required:
                flag = "required"
            elif "default" in prop:
                flag = f"optional, default {prop['default']!r}"
            else:
                flag = "optional"
            desc = prop.get("description", "")
            lines.append(f"    {key} ({_type_label(prop)}, {flag}): {desc}".rstrip(": "))
    lines += ["", "Returns the tool's JSON result as dict/list. Raises jouleon.ToolError on tool errors."]
    return "\n".join(lines)


def _make_tool_function(spec: Dict[str, Any]) -> Callable[..., Any]:
    name = spec["name"]
    schema = spec.get("input_schema") or {}
    props = schema.get("properties") or {}
    closed = schema.get("additionalProperties") is not True

    def tool(args_dict: Optional[Dict[str, Any]] = None, /, **kwargs: Any) -> Any:
        args = _merge(args_dict, kwargs)
        if closed:
            unknown = sorted(set(args) - set(props))
            if unknown:
                raise TypeError(f"{name}() got unexpected argument(s): {', '.join(unknown)}")
        return _native_call(name, args)

    tool.__name__ = name
    tool.__qualname__ = name
    tool.__module__ = __name__
    tool.__doc__ = _doc(spec)
    return tool


def _install_tool_functions() -> None:
    namespace = globals()
    for spec in _native_tools():
        name = spec["name"]
        if name in namespace:
            # Never shadow the package's own API; the test suite flags such a clash.
            continue
        namespace[name] = _make_tool_function(spec)
        __all__.append(name)


_install_tool_functions()
