#!/usr/bin/env python3
"""Evaluate a Jouleon project file and print its loss table.

The script calls the Jouleon tools ``validate_project`` and ``evaluate_project`` (the same tools
the assistant and the MCP server use) and formats their result. It adds no sums or shares of its
own: every number printed is a value returned by ``evaluate_project``.

Units: losses in W, junction and heat-sink temperatures in °C, efficiency dimensionless.

Examples::

    python evaluate_project.py ../tests/shared/examples/claude-code/projects/buck-48v-12v-20a.jouleon
    python evaluate_project.py ../tests/shared/examples/claude-code/projects/b6-shared-heatsink.jouleon --json
"""

import argparse
import json
import sys

import jouleon

COLUMNS = [
    ("part", "part"),
    ("conduction_w", "P_cond (W)"),
    ("switching_w", "P_sw (W)"),
    ("reverse_recovery_w", "P_rr (W)"),
    ("t_j_c", "T_j (°C)"),
]


def fmt(v, digits=4):
    """Format a number or ``None`` for the table."""
    if v is None:
        return "n/a"
    if isinstance(v, str):
        return v
    return f"{v:.{digits}f}"


def with_unit(v, unit):
    """Number with unit, or ``n/a`` without one."""
    return "n/a" if v is None else f"{fmt(v)} {unit}"


def table(result):
    """The loss table as text, one row per device in the order of the result."""
    rows = [[label for _, label in COLUMNS]]
    for d in result["devices"]:
        rows.append([fmt(d.get(key)) for key, _ in COLUMNS])
    widths = [max(len(r[i]) for r in rows) for i in range(len(COLUMNS))]
    lines = []
    for n, r in enumerate(rows):
        cells = [r[0].ljust(widths[0])] + [c.rjust(w) for c, w in zip(r[1:], widths[1:])]
        lines.append("  ".join(cells))
        if n == 0:
            lines.append("  ".join("-" * w for w in widths))
    lines.append("")
    lines.append(f"total_loss_w  {with_unit(result.get('total_loss_w'), 'W')}")
    lines.append(f"efficiency    {fmt(result.get('efficiency'), 6)}")
    lines.append(f"t_sink_c      {with_unit(result.get('t_sink_c'), '°C')}")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("project", help="path of a .jouleon file")
    p.add_argument("--json", action="store_true", help="print the evaluate_project result as JSON")
    args = p.parse_args(argv)

    try:
        with open(args.project, encoding="utf-8") as f:
            project = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read {args.project}: {e}", file=sys.stderr)
        return 2

    try:
        info = jouleon.call("validate_project", project=project)
        result = jouleon.call("evaluate_project", project=project)
    except jouleon.ToolError as e:
        print(f"jouleon: {e}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{info['name']} (format version {info['format_version']})")
        print()
        print(table(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
