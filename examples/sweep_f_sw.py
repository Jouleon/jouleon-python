#!/usr/bin/env python3
"""Sweep the switching frequency of a synchronous buck converter with Jouleon.

Every number in the output comes from the Jouleon tool ``buck_losses`` (called through
``jouleon.call``); this script only loops over f_sw and writes the results as CSV.

Defaults are the operating point of the reference case
``tests/reference/topology/buck-48v-12v-20a-si`` (48 V -> 12 V, 20 A, 4 A ripple, two
``example-si-100v`` switches, 2 K/W case-ambient each, 40 °C ambient).

Units: V, A, Hz, °C, K/W in the arguments; W and °C in the CSV (column suffixes).

Examples::

    python sweep_f_sw.py                                  # 50 kHz ... 500 kHz, 10 points, CSV to stdout
    python sweep_f_sw.py --f-sw 100e3 200e3 400e3 --out sweep.csv
    python sweep_f_sw.py --f-start 20e3 --f-stop 2e6 --points 25 --log
"""

import argparse
import csv
import math
import sys

import jouleon

COLUMNS = [
    "f_sw_hz",
    "duty",
    "high_side_conduction_w",
    "high_side_switching_w",
    "high_side_t_j_c",
    "low_side_conduction_w",
    "low_side_switching_w",
    "low_side_t_j_c",
    "total_w",
    "efficiency_switches_only",
]


def frequencies(args):
    """The list of switching frequencies in Hz (no physics: just the sweep grid)."""
    if args.f_sw:
        return list(args.f_sw)
    if args.points < 1:
        raise SystemExit("--points must be at least 1")
    if args.points == 1:
        return [args.f_start]
    if args.log:
        if args.f_start <= 0 or args.f_stop <= 0:
            raise SystemExit("--log needs --f-start and --f-stop > 0")
        a, b = math.log10(args.f_start), math.log10(args.f_stop)
        return [10 ** (a + (b - a) * k / (args.points - 1)) for k in range(args.points)]
    step = (args.f_stop - args.f_start) / (args.points - 1)
    return [args.f_start + step * k for k in range(args.points)]


def row(f_sw, r):
    """One CSV row from a buck_losses result (values passed through unchanged)."""
    hs, ls = r["high_side"], r["low_side"]
    return {
        "f_sw_hz": f_sw,
        "duty": r["duty"],
        "high_side_conduction_w": hs["conduction_w"],
        "high_side_switching_w": hs["switching_w"],
        "high_side_t_j_c": hs["t_j_c"],
        "low_side_conduction_w": ls["conduction_w"],
        "low_side_switching_w": ls["switching_w"],
        "low_side_t_j_c": ls["t_j_c"],
        "total_w": r["total_w"],
        "efficiency_switches_only": r.get("efficiency_switches_only"),
    }


def sweep(args):
    """Call buck_losses once per frequency and return the rows."""
    rows = []
    for f_sw in frequencies(args):
        r = jouleon.call(
            "buck_losses",
            v_in=args.v_in,
            v_out=args.v_out,
            i_out=args.i_out,
            i_ripple=args.i_ripple,
            f_sw=f_sw,
            high_side=args.high_side,
            low_side=args.low_side,
            t_ambient=args.t_ambient,
            r_th_case_ambient=args.r_th_case_ambient,
        )
        rows.append(row(f_sw, r))
    return rows


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--v-in", type=float, default=48.0, help="input voltage in V (default 48)")
    p.add_argument("--v-out", type=float, default=12.0, help="output voltage in V (default 12)")
    p.add_argument("--i-out", type=float, default=20.0, help="output current in A (default 20)")
    p.add_argument(
        "--i-ripple", type=float, default=4.0, help="peak-to-peak inductor ripple in A (default 4)"
    )
    p.add_argument("--high-side", default="example-si-100v", help="library id of the high-side switch")
    p.add_argument("--low-side", default="example-si-100v", help="library id of the low-side switch")
    p.add_argument("--t-ambient", type=float, default=40.0, help="ambient temperature in °C (default 40)")
    p.add_argument(
        "--r-th-case-ambient",
        type=float,
        default=2.0,
        help="case-to-ambient thermal resistance per switch in K/W (default 2)",
    )
    p.add_argument("--f-sw", type=float, nargs="+", help="explicit switching frequencies in Hz")
    p.add_argument("--f-start", type=float, default=50e3, help="first frequency in Hz (default 50e3)")
    p.add_argument("--f-stop", type=float, default=500e3, help="last frequency in Hz (default 500e3)")
    p.add_argument("--points", type=int, default=10, help="number of frequencies (default 10)")
    p.add_argument("--log", action="store_true", help="logarithmic instead of linear spacing")
    p.add_argument("--out", help="write the CSV to this file instead of stdout")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        rows = sweep(args)
    except jouleon.ToolError as e:
        print(f"jouleon: {e}", file=sys.stderr)
        return 1
    out = open(args.out, "w", newline="", encoding="utf-8") if args.out else sys.stdout
    try:
        w = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    finally:
        if args.out:
            out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
