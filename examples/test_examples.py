"""Tests of the example scripts (no network).

Expected values are read from the reference cases ``tests/reference/**/case.json`` of the
umbrella repo jouleon/jouleon (copies in ``tests/shared/reference``; independently derived, see
``tests/reference/README.md`` there); they are never computed here.

Run (after ``maturin develop --release`` in the repository root)::

    pytest examples
"""

import csv
import io
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import jouleon

HERE = Path(__file__).resolve().parent
# Copies of example projects and reference cases of the umbrella repo jouleon/jouleon
# (scripts/test-data.sh there checks that they equal their sources).
SHARED = HERE.parent / "tests" / "shared"
PROJECTS = SHARED / "examples" / "claude-code" / "projects"
REFERENCE = SHARED / "reference"


def expected(case_id):
    """``{json_path: (value, tolerance dict)}`` of a reference case."""
    with (REFERENCE / case_id / "case.json").open(encoding="utf-8") as f:
        case = json.load(f)
    return {e["path"]: e for e in case["expected"]}, case


def close(actual, entry):
    """Check ``actual`` against one expected entry with its own tolerance."""
    return math.isclose(
        actual, entry["value"], rel_tol=entry.get("rel_tol", 0.0), abs_tol=entry.get("abs_tol", 0.0)
    )


def run(script, *args):
    """Run an example script in a subprocess and return stdout (fails on non-zero exit)."""
    p = subprocess.run(
        [sys.executable, str(HERE / script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert p.returncode == 0, p.stderr
    return p.stdout


# --- sweep_f_sw.py ------------------------------------------------------------------------------


def test_sweep_csv_shape_and_reference_point():
    exp, case = expected("topology/buck-48v-12v-20a-si")
    # The script defaults are the operating point of this reference case.
    assert case["input"]["f_sw"] == 200e3
    out = run("sweep_f_sw.py", "--f-sw", "100e3", "200e3", "400e3")
    rows = list(csv.DictReader(io.StringIO(out)))
    assert len(rows) == 3
    assert list(rows[0].keys())[0] == "f_sw_hz"
    assert "total_w" in rows[0] and "high_side_t_j_c" in rows[0]
    assert [float(r["f_sw_hz"]) for r in rows] == [100e3, 200e3, 400e3]

    at_200k = rows[1]
    assert close(float(at_200k["duty"]), exp["/duty"])
    assert close(float(at_200k["total_w"]), exp["/total_w"])
    assert close(float(at_200k["high_side_switching_w"]), exp["/high_side/switching_w"])
    assert close(float(at_200k["high_side_t_j_c"]), exp["/high_side/t_j_c"])
    assert close(float(at_200k["low_side_t_j_c"]), exp["/low_side/t_j_c"])


def test_sweep_default_grid_and_out_file(tmp_path):
    target = tmp_path / "sweep.csv"
    assert run("sweep_f_sw.py", "--out", str(target)) == ""
    rows = list(csv.DictReader(target.open(encoding="utf-8")))
    assert len(rows) == 10
    assert float(rows[0]["f_sw_hz"]) == 50e3
    assert float(rows[-1]["f_sw_hz"]) == 500e3


def test_sweep_tool_error_exits_1():
    p = subprocess.run(
        [sys.executable, str(HERE / "sweep_f_sw.py"), "--high-side", "no-such-part", "--f-sw", "1e5"],
        capture_output=True,
        text=True,
    )
    assert p.returncode == 1
    assert "jouleon:" in p.stderr


# --- evaluate_project.py ------------------------------------------------------------------------


def test_evaluate_buck_project_json_matches_reference():
    exp, _ = expected("topology/buck-48v-12v-20a-si")
    result = json.loads(run("evaluate_project.py", str(PROJECTS / "buck-48v-12v-20a.jouleon"), "--json"))
    assert [d["part"] for d in result["devices"]] == ["high_side", "low_side"]
    hs, ls = result["devices"]
    assert close(hs["switching_w"], exp["/high_side/switching_w"])
    assert close(hs["conduction_w"], exp["/high_side/conduction_w"])
    assert close(hs["t_j_c"], exp["/high_side/t_j_c"])
    assert close(ls["t_j_c"], exp["/low_side/t_j_c"])
    assert close(result["total_loss_w"], exp["/total_w"])
    assert result["t_sink_c"] is None


def test_evaluate_b6_project_table_matches_reference():
    exp, _ = expected("topology/b6-shared-heatsink")
    path = str(PROJECTS / "b6-shared-heatsink.jouleon")
    text = run("evaluate_project.py", path)
    lines = text.splitlines()
    assert lines[0].startswith("B6 600 V")
    header = next(line for line in lines if line.startswith("part"))
    assert "P_cond (W)" in header and "T_j (°C)" in header
    device_rows = [line for line in lines if line.startswith(("igbt_", "diode_"))]
    assert len(device_rows) == 12
    total_line = next(line for line in lines if line.startswith("total_loss_w"))
    assert close(float(total_line.split()[1]), {**exp["/total_w"], "rel_tol": 1e-5})  # 4 decimals

    result = json.loads(run("evaluate_project.py", path, "--json"))
    assert close(result["total_loss_w"], exp["/total_w"])
    assert close(result["t_sink_c"], exp["/t_sink_c"])
    assert close(result["devices"][0]["t_j_c"], exp["/devices/0/t_j_c"])
    assert close(result["devices"][6]["t_j_c"], exp["/devices/6/t_j_c"])


def test_evaluate_missing_file_exits_2(tmp_path):
    p = subprocess.run(
        [sys.executable, str(HERE / "evaluate_project.py"), str(tmp_path / "missing.jouleon")],
        capture_output=True,
        text=True,
    )
    assert p.returncode == 2


# --- claude_agent.py ----------------------------------------------------------------------------


def test_agent_dry_run_lists_every_tool():
    sent = json.loads(run("claude_agent.py", "--dry-run"))
    names = [t["name"] for t in sent]
    assert names == [t["name"] for t in jouleon.tools()]
    for t in sent:
        assert set(t) == {"name", "description", "input_schema"}
        assert t["input_schema"]["type"] == "object"
        assert t["description"]


def test_agent_dry_run_needs_no_key_and_no_anthropic(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    code = (
        "import sys, runpy; sys.argv = ['claude_agent.py', '--dry-run'];\n"
        "sys.modules['anthropic'] = None  # any import of anthropic would now fail\n"
        "try:\n"
        f"    runpy.run_path({str(HERE / 'claude_agent.py')!r}, run_name='__main__')\n"
        "except SystemExit as e:\n"
        "    assert e.code == 0, e.code\n"
        "assert sys.modules['anthropic'] is None\n"
        "loaded = [m for m in ('socket', 'ssl', 'http.client', 'httpx') if m in sys.modules]\n"
        "assert not loaded, loaded\n"
    )
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout)


def _load_agent():
    import importlib.util

    spec = importlib.util.spec_from_file_location("claude_agent", HERE / "claude_agent.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_agent_tool_results_pass_through_and_errors():
    agent = _load_agent()
    exp, case = expected("topology/buck-48v-12v-20a-si")
    blocks = [
        SimpleNamespace(type="text", text="calling tools"),
        SimpleNamespace(type="tool_use", id="toolu_1", name="buck_losses", input=case["input"]),
        SimpleNamespace(type="tool_use", id="toolu_2", name="buck_losses", input={"v_out": 12}),
    ]
    results = agent.tool_results(blocks, log=io.StringIO())
    assert [r["tool_use_id"] for r in results] == ["toolu_1", "toolu_2"]

    ok = results[0]
    assert "is_error" not in ok
    assert close(json.loads(ok["content"])["total_w"], exp["/total_w"])

    err = results[1]
    assert err["is_error"] is True
    assert "v_in" in err["content"]


def test_agent_without_question_exits_2():
    p = subprocess.run([sys.executable, str(HERE / "claude_agent.py")], capture_output=True, text=True)
    assert p.returncode == 2


@pytest.mark.parametrize("script", ["sweep_f_sw.py", "evaluate_project.py", "claude_agent.py"])
def test_scripts_have_help(script):
    assert "usage" in run(script, "--help").lower()


# --- c_controller ------------------------------------------------------------------------------


def controlled_buck(folder, script):
    """The lines ``(t in ms, v_out in V, duty)`` a script of the C controller example prints."""
    p = subprocess.run(
        [sys.executable, str(folder / script)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert p.returncode == 0, p.stderr
    rows = []
    for line in p.stdout.splitlines():
        words = line.replace("=", " ").split()
        rows.append((float(words[1]), float(words[4]), float(words[-1])))
    return rows


def check_controlled_buck(rows):
    """12 V before and after the load step at 5 ms, a dip in between, and the duty cycle of the
    volt-second balance: V_in D = V_out + I (r_on + R_L), 5 mΩ in total, I = 10 A and 20 A (the
    dead time of 2 x 50 ns moves it by less than 0.02)."""
    before = [r for r in rows if r[0] <= 5.0][-1]
    after = rows[-1]
    for (_, v, duty), i in ((before, 10.0), (after, 20.0)):
        assert v == pytest.approx(12.0, abs=0.05)
        assert duty == pytest.approx((12.0 + 5e-3 * i) / 48.0, abs=0.02)
    assert min(r[1] for r in rows if r[0] > 5.0) < 11.9


def test_controlled_buck_in_python():
    check_controlled_buck(controlled_buck(HERE / "c_controller", "pi_buck.py"))


def test_controlled_buck_in_c(tmp_path):
    cc = shutil.which("cc") or shutil.which("gcc")
    if cc is None or sys.platform == "win32":
        pytest.skip("no C compiler")
    for f in (HERE / "c_controller").iterdir():
        if f.is_file():
            shutil.copy(f, tmp_path)
    library = tmp_path / "pi_controller.so"
    source = tmp_path / "pi_controller.c"
    subprocess.run([cc, "-O2", "-shared", "-fPIC", "-o", str(library), str(source)], check=True)
    rows = controlled_buck(tmp_path, "buck_c.py")
    check_controlled_buck(rows)
    # The same algorithm in C and in Python.
    assert rows == controlled_buck(HERE / "c_controller", "pi_buck.py")
