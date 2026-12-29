"""Tests of the Python package against the shared tool definitions and the reference cases.

Expected values come from ``tests/reference/**/case.json`` (independently derived, see
``tests/reference/README.md``); they are read here, never computed by Jouleon.

Run: ``maturin develop`` (in crates/jouleon-py) and then ``pytest``.
"""

import inspect
import json
import math
from pathlib import Path

import pytest

import jouleon

# Copies of the reference cases and example projects of the umbrella repo jouleon/jouleon
# (scripts/test-data.sh there checks that they equal their sources).
SHARED = Path(__file__).resolve().parent / "shared"
REFERENCE_DIR = SHARED / "reference"


def _load_cases():
    cases = []
    for path in sorted(REFERENCE_DIR.glob("**/case.json")):
        with path.open(encoding="utf-8") as f:
            case = json.load(f)
        case["_path"] = path
        cases.append(case)
    return cases


CASES = _load_cases()


def _active(tool, include_errors=False):
    return [
        c
        for c in CASES
        if c.get("tool") == tool
        and c.get("status") == "active"
        and not c.get("slow", False)
        and bool(c.get("expect_error", False)) == include_errors
    ]


def _pointer(value, pointer):
    """Resolve a JSON pointer (RFC 6901) in a Python object."""
    if pointer == "":
        return value
    for raw in pointer.lstrip("/").split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def _check_expected(case, result):
    """Same rule as the Rust runner: |got - want| <= max(abs_tol, rel_tol * |want|)."""
    for e in case["expected"]:
        got = _pointer(result, e["path"])
        want = e["value"]
        allowed = max(e.get("abs_tol", 0.0), e.get("rel_tol", 0.0) * abs(want))
        assert isinstance(got, (int, float)), f"{case['id']} {e['path']}: {got!r}"
        assert not math.isnan(got) and abs(got - want) <= allowed, (
            f"{case['id']} {e['path']}: got {got}, expected {want} (allowed {allowed:.3e})"
        )


# --- the tool list mirrors the specs ----------------------------------------------------------


def test_tools_have_name_description_and_object_schema():
    specs = jouleon.tools()
    assert specs, "no tools"
    names = [s["name"] for s in specs]
    assert len(names) == len(set(names)), f"duplicate tool names: {names}"
    for s in specs:
        assert set(s) == {"name", "description", "input_schema"}
        assert isinstance(s["name"], str) and s["name"]
        assert isinstance(s["description"], str) and s["description"]
        assert s["input_schema"]["type"] == "object"
        assert isinstance(s["input_schema"].get("properties", {}), dict)


def test_every_spec_has_a_generated_function():
    names = [s["name"] for s in jouleon.tools()]
    for s in jouleon.tools():
        fn = getattr(jouleon, s["name"], None)
        assert callable(fn), f"no function for tool {s['name']}"
        assert fn.__name__ == s["name"]
        assert fn.__doc__.startswith(s["description"])
        for key in s["input_schema"].get("properties", {}):
            assert key in fn.__doc__, f"{s['name']}.__doc__ misses {key}"
        assert s["name"] in jouleon.__all__
    # The generated functions are exactly the specs: nothing extra, no clash with the package API.
    api = {"ToolError", "__version__", "call", "tools"}
    assert set(jouleon.__all__) == api | set(names)
    assert api.isdisjoint(names)


def test_every_spec_name_is_known_to_call():
    # Names in specs() and in call() agree: no spec name is rejected as unknown.
    for s in jouleon.tools():
        try:
            jouleon.call(s["name"])
        except jouleon.ToolError as e:
            assert "unknown tool" not in str(e), f"{s['name']}: {e}"


def test_reference_case_tools_are_listed():
    names = {s["name"] for s in jouleon.tools()}
    active = {c["tool"] for c in CASES if c.get("status") == "active"}
    assert active, "no active reference cases found"
    assert active <= names, f"active reference case tools missing: {sorted(active - names)}"


def test_version():
    assert isinstance(jouleon.__version__, str)
    assert jouleon.__version__.count(".") == 2


# --- results against reference cases ---------------------------------------------------------


BUCK_CASES = _active("buck_losses")


@pytest.mark.parametrize("case", BUCK_CASES, ids=[c["id"] for c in BUCK_CASES])
def test_buck_losses_reference_cases(case):
    _check_expected(case, jouleon.buck_losses(**case["input"]))


def test_buck_losses_has_reference_cases():
    assert any(c["id"] == "topology/buck-48v-12v-20a-si" for c in BUCK_CASES)


def test_call_and_generated_function_agree():
    case = next(c for c in BUCK_CASES if c["id"] == "topology/buck-48v-12v-20a-si")
    by_dict = jouleon.call("buck_losses", case["input"])
    by_kwargs = jouleon.call("buck_losses", **case["input"])
    by_fn = jouleon.buck_losses(case["input"])
    assert by_dict == by_kwargs == by_fn
    _check_expected(case, by_dict)


FIELD2D_CASE_IDS = ["field2d/bar-rdc"]


@pytest.mark.parametrize("case_id", FIELD2D_CASE_IDS)
def test_field2d_reference_case(case_id):
    case = next(c for c in CASES if c["id"] == case_id)
    assert case["status"] == "active" and not case.get("slow", False)
    fn = getattr(jouleon, case["tool"])
    _check_expected(case, fn(**case["input"]))


def test_list_components_contains_every_part_used_by_reference_cases():
    components = jouleon.list_components()
    assert isinstance(components, list) and components
    ids = [c["id"] for c in components]
    assert len(ids) == len(set(ids))
    for c in components:
        assert c["kind"] in ("mosfet", "igbt", "thyristor"), c
        if c["kind"] == "mosfet":
            assert {"id", "description", "technology", "r_ds_on_25", "r_th_jc", "v_ds_max"} <= set(c)
        elif c["kind"] == "igbt":
            assert {"id", "description", "technology", "v_ces_max", "i_c_nom", "r_th_jc"} <= set(c)
        else:
            assert {"id", "description", "i_t_av", "t_q", "r_th_jc"} <= set(c)
    assert any(c["kind"] == "igbt" for c in components), "list_components lists no IGBT"
    used = set()
    for case in CASES:
        if case.get("status") != "active":
            continue
        for key, value in case.get("input", {}).items():
            # Library ids are strings; resistive switches ({"r_on": ...}) are not parts.
            # device_id covers MOSFETs (buck tools) and IGBTs (b6 tools), both listed.
            ids_key = key in ("high_side", "low_side", "high_side_id", "low_side_id", "device_id")
            if ids_key and isinstance(value, str):
                used.add(value)
    assert used, "no component ids found in reference cases"
    assert used <= set(ids), f"missing components: {sorted(used - set(ids))}"


# --- errors -----------------------------------------------------------------------------------


def test_tool_error_is_value_error():
    assert issubclass(jouleon.ToolError, ValueError)


def test_missing_required_argument_raises_tool_error():
    case = next(c for c in BUCK_CASES if c["id"] == "topology/buck-48v-12v-20a-si")
    args = dict(case["input"])
    del args["v_in"]
    with pytest.raises(jouleon.ToolError, match="v_in"):
        jouleon.buck_losses(**args)


def test_unknown_component_raises_tool_error():
    case = next(c for c in BUCK_CASES if c["id"] == "topology/buck-48v-12v-20a-si")
    with pytest.raises(jouleon.ToolError, match="unknown component"):
        jouleon.call("buck_losses", case["input"] | {"high_side": "no-such-part"})


@pytest.mark.parametrize(
    "case",
    [c for c in CASES if c.get("status") == "active" and c.get("expect_error") and not c.get("slow")],
    ids=lambda c: c["id"],
)
def test_expect_error_cases_raise_tool_error(case):
    with pytest.raises(jouleon.ToolError):
        jouleon.call(case["tool"], case["input"])


def test_unknown_tool_raises():
    with pytest.raises(jouleon.ToolError, match="unknown tool"):
        jouleon.call("no_such_tool", {})
    assert not hasattr(jouleon, "no_such_tool")


def test_unexpected_keyword_raises_type_error():
    with pytest.raises(TypeError, match="v_inn"):
        jouleon.buck_losses(v_inn=48)


def test_argument_in_dict_and_keyword_raises_type_error():
    with pytest.raises(TypeError, match="v_in"):
        jouleon.call("buck_losses", {"v_in": 48}, v_in=48)


def test_non_json_arguments_are_rejected():
    with pytest.raises(ValueError, match="finite"):
        jouleon.call("buck_losses", {"v_in": float("nan")})
    with pytest.raises(TypeError):
        jouleon.call("buck_losses", {"v_in": object()})
    with pytest.raises(TypeError):
        jouleon.call("buck_losses", {1: 2})
    with pytest.raises(TypeError):
        jouleon.call("buck_losses", [1, 2])


def test_json_types_round_trip_through_results():
    result = jouleon.list_components()
    assert all(isinstance(c["id"], str) for c in result)
    assert all(isinstance(c["r_ds_on_25"], float) for c in result if c["kind"] == "mosfet")


def test_generated_functions_accept_keywords_only_after_args_dict():
    params = inspect.signature(jouleon.buck_losses).parameters
    assert [p.kind for p in params.values()] == [
        inspect.Parameter.POSITIONAL_ONLY,
        inspect.Parameter.VAR_KEYWORD,
    ]


def test_number_like_arguments_are_accepted():
    # Objects that are not int/float subclasses but convert (like numpy.int64 / numpy.float32).
    class Index:
        def __init__(self, v):
            self.v = v

        def __index__(self):
            return self.v

    class Float:
        def __init__(self, v):
            self.v = v

        def __float__(self):
            return self.v

    case = next(c for c in BUCK_CASES if c["id"] == "topology/buck-48v-12v-20a-si")
    args = dict(case["input"])
    args["v_in"] = Index(int(args["v_in"]))
    args["r_th_case_ambient"] = Float(float(args["r_th_case_ambient"]))
    _check_expected(case, jouleon.buck_losses(**args))


# --- circuit tools (modes 2 and 3, P4-AI-01) --------------------------------------------------


CIRCUIT_TOOLS = ("transient_simulate", "periodic_steady_state")
CIRCUIT_CASES = [c for tool in CIRCUIT_TOOLS for c in _active(tool)]


def test_circuit_tools_are_exposed():
    names = {s["name"] for s in jouleon.tools()}
    for tool in CIRCUIT_TOOLS:
        assert tool in names
        assert callable(getattr(jouleon, tool))


def test_circuit_tools_have_reference_cases():
    tools = {c["tool"] for c in CIRCUIT_CASES}
    assert tools == set(CIRCUIT_TOOLS), tools


@pytest.mark.parametrize("case", CIRCUIT_CASES, ids=[c["id"] for c in CIRCUIT_CASES])
def test_circuit_reference_cases_through_generic_call(case):
    _check_expected(case, jouleon.call(case["tool"], case["input"]))


def test_circuit_tools_invalid_input_raises_tool_error():
    with pytest.raises(jouleon.ToolError, match="circuit.elements"):
        jouleon.transient_simulate(t_stop=1e-3, dt_max=1e-5)
    case = next(c for c in CIRCUIT_CASES if c["tool"] == "periodic_steady_state")
    with pytest.raises(jouleon.ToolError, match="unknown template"):
        jouleon.call("periodic_steady_state", case["input"] | {"template": "buckboost"})


# --- magnetics and field2d sweep / map tools (P5-AI-06) ---------------------------------------


MAGNETICS_TOOLS = ("magnetics_losses", "field2d_rac_sweep", "field2d_field_map")
MAGNETICS_CASES = _active("magnetics_losses")


def test_magnetics_tools_are_exposed():
    names = {s["name"] for s in jouleon.tools()}
    for tool in MAGNETICS_TOOLS:
        assert tool in names
        assert callable(getattr(jouleon, tool))


def test_magnetics_losses_has_reference_cases():
    assert len(MAGNETICS_CASES) >= 5


@pytest.mark.parametrize("case", MAGNETICS_CASES, ids=[c["id"] for c in MAGNETICS_CASES])
def test_magnetics_reference_cases_through_generic_call(case):
    by_call = jouleon.call(case["tool"], case["input"])
    assert by_call == jouleon.magnetics_losses(**case["input"])
    _check_expected(case, by_call)


def test_rac_sweep_table_feeds_magnetics_losses():
    sweep = jouleon.call(
        "field2d_rac_sweep",
        {
            "template": "round_wire",
            "geometry": {"radius": 5e-4, "r_return": 5e-3},
            "materials": {"sigma": 5.8e7},
            "fineness": 0.5,
            "frequencies": [1e5, 2e5],
            "length": 1.0,
            "current": {"kind": "sine", "f": 1e5, "i_rms": 1.0},
        },
    )
    table = sweep["f_r_table"]
    assert table["kind"] == "table" and len(table["f"]) == 2
    loss = jouleon.magnetics_losses(
        winding={
            "r_dc_20": sweep["r_dc_ohm_per_m"],
            "conductor": {"alpha_20": 0.0},
            "t_winding": 20.0,
            "f_r": table,
            "current": {"kind": "sine", "f": 1e5, "i_rms": 1.0},
        }
    )
    assert loss["winding"]["p_winding_w"] == sweep["winding"]["p_winding_w"]


def test_field_map_respects_max_triangles():
    m = jouleon.field2d_field_map(
        template="round_wire",
        geometry={"radius": 5e-4, "r_return": 5e-3},
        materials={"sigma": 5.8e7},
        fineness=0.5,
        refinement=1,
        frequency=1e5,
        max_triangles=5000,
    )
    assert len(m["triangles"]) <= 5000
    assert len(m["values"]) == len(m["triangles"]) == len(m["regions"])
    assert m["unit"] == "A/m^2"


def test_magnetics_invalid_input_raises_tool_error():
    with pytest.raises(jouleon.ToolError, match="core, winding or both"):
        jouleon.magnetics_losses()
    with pytest.raises(jouleon.ToolError, match="max_triangles"):
        jouleon.field2d_field_map(
            template="round_wire",
            geometry={"radius": 5e-4, "r_return": 5e-3},
            materials={"sigma": 5.8e7},
            frequency=1e5,
            max_triangles=0,
        )


# --- field2d thermal / transient tools (V12-AI-01) --------------------------------------------


FIELD2D_V12_TOOLS = ("field2d_thermal", "field2d_transient")


def test_field2d_v12_tools_are_exposed():
    names = {s["name"] for s in jouleon.tools()}
    for tool in FIELD2D_V12_TOOLS:
        assert tool in names
        assert callable(getattr(jouleon, tool))


def test_field2d_thermal_function_matches_generic_call():
    args = {
        "template": "insulated_round_wire",
        "geometry": {"r_wire": 1e-3, "r_insulation": 2e-3},
        "materials": {"lambda_wire": 400.0, "lambda_insulation": 0.2},
        "boundary": {"h": 10.0, "t_amb": 25.0},
        "q": 1e7,
        "fineness": 0.25,
        "points": [[0.0, 0.0]],
    }
    r = jouleon.field2d_thermal(**args)
    assert r == jouleon.call("field2d_thermal", args)
    # The point sits on the hottest mesh node; its barycentric interpolation (weights summing
    # to 1 in floating point) can exceed the nodal maximum by an ulp, as seen on Windows
    # (291.89413314000757 vs 291.8941331400075). Allow that rounding, not a physical excess.
    assert r["points"][0]["t_c"] <= r["t_max_c"] * (1.0 + 1e-12)


def test_field2d_transient_invalid_input_raises_tool_error():
    with pytest.raises(jouleon.ToolError, match="model"):
        jouleon.field2d_transient(
            template="custom", h=1e-6, t_stop=1e-6, waveform={"kind": "step", "value": 1.0}
        )


# --- 2.0 tools (V20-AI-01): mission, magnetics designer, optimizer, schematic -----------------


V20_TOOLS = (
    "load_profile_simulate",
    "magnetics_design",
    "optimize_design",
    "schematic_to_netlist",
    "schematic_simulate",
)



def _example(name):
    with (SHARED / "examples" / "projects" / name).open(encoding="utf-8") as f:
        return json.load(f)


def test_v20_tools_are_exposed():
    names = {s["name"] for s in jouleon.tools()}
    for tool in V20_TOOLS:
        assert tool in names
        assert callable(getattr(jouleon, tool))


def test_load_profile_simulate_matches_generic_call():
    project = _example("buck-drive-cycle.jouleon")
    r = jouleon.load_profile_simulate(project=project, max_points=20)
    assert r == jouleon.call("load_profile_simulate", {"project": project, "max_points": 20})
    for d in r["devices"]:
        assert d["t_j_min_c"] <= d["t_j_max_c"]
    assert len(r["series"]["time_s"]) <= 20


def test_magnetics_design_propose_is_a_proposal():
    project = _example("buck-inductor-design.jouleon")
    r = jouleon.magnetics_design(project=project, action="propose", target={"l_target": 22e-6})
    assert r["action"] == "propose"
    assert r["smallest_turns"] is not None
    assert all(c["turns"] >= r["smallest_turns"] for c in r["candidates"])
    assert project == _example("buck-inductor-design.jouleon")


def test_optimize_design_returns_a_proposal_and_keeps_the_project():
    project = _example("buck-optimizer.jouleon")
    r = jouleon.optimize_design(project=project)
    p = r["proposal"]["parameters"][0]
    assert p["parameter"] == "switching_frequency" and p["unit"] == "Hz"
    assert 16000.0 <= p["value"] <= 200000.0
    assert project == _example("buck-optimizer.jouleon")


def test_schematic_create_simulates_a_new_circuit():
    # 10 V through 1 kΩ into 1 µF: v(RC) = 10 V · (1 - 1/e), closed form.
    circuit = {
        "elements": [
            {"kind": "voltage_source", "name": "V1", "nodes": ["in", "0"], "v": 10.0},
            {"kind": "resistor", "name": "R1", "nodes": ["in", "out"], "r": 1000.0},
            {"kind": "capacitor", "name": "C1", "nodes": ["out", "0"], "c": 1e-6},
        ]
    }
    r = jouleon.schematic_create(circuit=circuit, title="RC", probes=["out"])
    assert r["saved"] is False
    assert r["schematic"]["title"] == "RC"
    s = jouleon.schematic_simulate(
        schematic=r["schematic"], t_stop=2e-3, dt_max=1e-5, sample_times=[1e-3]
    )
    assert s["samples"]["v_out"][0] == pytest.approx(10.0 * (1 - math.exp(-1)), abs=1e-3)


def test_schematic_to_netlist_and_simulate():
    with (SHARED / "jouleon-io" / "data" / "schematic_buck.jsch.json").open(
        encoding="utf-8"
    ) as f:
        schematic = json.load(f)
    n = jouleon.schematic_to_netlist(schematic=schematic)
    assert n["spice"].rstrip().endswith(".end")
    r = jouleon.schematic_simulate(
        schematic=schematic, t_stop=2e-5, dt_max=1e-7, sample_times=[2e-5]
    )
    assert r["nodes"] == n["nodes"]


def test_v20_tools_raise_tool_error_without_project():
    for tool in ("load_profile_simulate", "optimize_design", "magnetics_design"):
        with pytest.raises(jouleon.ToolError, match="project"):
            jouleon.call(tool, {})


# --- v2.3.0 topology tools (V23-AI-01) ---------------------------------------------------------

TOPOLOGY_TOOLS = (
    "boost_losses",
    "dab_losses",
    "full_bridge_losses",
    "flyback_losses",
    "push_pull_losses",
    "cllc_losses",
    "bidirectional_cll_losses",
)


def test_topology_tools_are_exposed_and_have_active_reference_cases():
    names = {s["name"] for s in jouleon.tools()}
    for tool in TOPOLOGY_TOOLS:
        assert tool in names
        assert callable(getattr(jouleon, tool))
        assert _active(tool), tool


@pytest.mark.parametrize(
    "case",
    [c for tool in TOPOLOGY_TOOLS for c in _active(tool)],
    ids=lambda c: c["id"],
)
def test_topology_reference_cases(case):
    _check_expected(case, jouleon.call(case["tool"], case["input"]))


def test_lc_tools():
    # Hand-worked closed forms: L = A_L·N² = 100 nH·20² = 40 µH; buck 48 V → 12 V, ΔI = 4 A,
    # 200 kHz: L = 36·0.25/(4·200e3) = 11.25 µH, C = ΔI/(8·f·ΔV) = 4/(8·200e3·0.05) = 50 µF.
    r = jouleon.lc_from_parameters(model="inductance_factor", a_l=100e-9, turns=20)
    assert math.isclose(r["l_h"], 40e-6, rel_tol=1e-12)
    r = jouleon.converter_filter_design(
        topology="buck", v_in=48, v_out=12, i_out=20, f_sw=200e3, i_ripple=4, delta_v=0.05
    )
    assert math.isclose(r["l_h"], 11.25e-6, rel_tol=1e-9)
    assert math.isclose(r["c_out_f"], 50e-6, rel_tol=1e-9)


def test_controller_design():
    # Figures of given gains from tests/oracle/v38_control_design.py of the umbrella repo
    # (eigenvalues of the closed loop, independent of jouleon-core).
    plant = dict(
        topology="buck", v_in=48, v_out=12, i_out=20, l=4.7e-6, c_out=200e-6,
        r_l=5e-3, r_esr=2e-3, f_sw=200e3,
    )
    r = jouleon.controller_design(**plant, kp=4e-3, ki=300, kd=6e-7, t_f=2.5e-6)["full_load"]
    assert math.isclose(r["phase_margin_deg"], 68.90014, rel_tol=1e-6)
    assert math.isclose(r["gain_margin"], 5.710268, rel_tol=1e-6)
    assert math.isclose(r["deviation_v_per_a"], 0.08574275, rel_tol=1e-6)
    r = jouleon.controller_design(**plant, i_out_min=5)
    assert r["law"] == "pid" and r["gains"]["kd"] > 0
    assert min(r[k]["phase_margin_deg"] for k in ("full_load", "min_load")) > 59.9


def test_import_plecs_model():
    # Example file of jouleon-io with round numbers (no real part), worked out by hand.
    file = SHARED / "jouleon-io/data/plecs_example.xml"
    r = jouleon.import_plecs_model(
        file=str(file), i=50, v=800, t_j=125, variables={"Rgon": 10}
    )
    # 0.2 mJ, 1.8/1.2 (gate resistance), 1.1 (temperature); 2.2 V / 50 A, 1.4.
    assert math.isclose(r["values"]["e_on"], 0.33e-3, rel_tol=1e-9)
    assert math.isclose(r["values"]["r_ds_on"], 0.0616, rel_tol=1e-9)
    assert math.isclose(r["values"]["r_th_jc"], 0.5, rel_tol=1e-9)
    assert r["saved"] is False


def test_double_pulse_test():
    test = dict(
        device="example-detailed-sic-1200v",
        v_bus=800,
        i_load=30,
        drive=dict(v_on=15, v_off=-4, r_g_on=10, r_g_off=5),
        l_loop=20e-9,
    )
    r = jouleon.double_pulse_test(**test)
    # The overshoot is at least half of L * di/dt of the loop without the packages.
    off = r["turn_off"]
    assert 800 + 0.5 * 20e-9 * off["di_dt"] < off["v_ds_peak"] < 1200
    # More than turn-on and recovery, less than the sum of all figures, which overlap.
    on = r["turn_on"]
    parts = on["energy"] + on["loop_loss"] + off["energy"] + off["loop_loss"] + r["e_rec"]
    assert on["energy"] + r["e_rec"] < r["loss"] < parts
    # A larger gate resistance makes the edges slower and the loss larger.
    test["drive"] = dict(test["drive"], r_g_on=30, r_g_off=30)
    slow = jouleon.double_pulse_test(**test)
    assert slow["turn_on"]["dv_dt"] < on["dv_dt"] and slow["loss"] > r["loss"]


def test_switching_edge():
    schematic = json.loads((SHARED / "jouleon-io/data/schematic_buck.jsch.json").read_text())
    run = dict(schematic=schematic, t_stop=20e-6, dt_max=0.1e-6)
    edges = jouleon.switching_edge(**run)["edges"]
    # 100 kHz, duty 0.25: HS turns on at 10 us and off at 12.5 us.
    t = [e["t"] for e in edges if e["element"] == "HS" and e["on"]]
    assert any(math.isclose(x, 10e-6, rel_tol=1e-6) for x in t)
    r = jouleon.switching_edge(
        **run,
        t_edge=10e-6,
        element="HS",
        t_dead=60e-9,
        l_stray=5e-9,
        device="example-detailed-sic-1200v",
        drive=dict(v_on=15, v_off=-4, r_g_on=10, r_g_off=10),
    )
    assert r["edge"]["element"] == "HS"
    assert {d["element"] for d in r["devices"]} == {"HS", "LS"}
    assert all(d["heat"] > 0 for d in r["devices"])


def test_conducted_emission_matches_ngspice():
    # The half bridge of the ngspice comparison in jouleon-core: 107.76 dBuV in line 2 at the 11th
    # harmonic, 34.76 dB above the 73 dBuV of class A.
    project = json.loads(
        (SHARED / "jouleon-io/data/v16_emc_half_bridge.jouleon").read_text(encoding="utf-8")
    )
    r = jouleon.conducted_emission(project=project)
    worst = r["margins"][0]["worst"]
    at = [w for w in worst if w["trace"] == "line_2" and math.isclose(w["f"], 1.1e6, rel_tol=1e-6)]
    assert at and abs(at[0]["margin"] + 34.76) < 0.2
    assert any("not measured" in n for n in r["notes"])


def test_emc_filter_design_and_trade_off():
    project = json.loads(
        (SHARED / "jouleon-io/data/v16_emc_half_bridge.jouleon").read_text(encoding="utf-8")
    )
    r = jouleon.emc_filter_design(project=project, c_y_max=47e-9, reserve=6)
    # Class A without a filter: far above the limit; with it the reserve is kept.
    assert r["before"]["smallest_margin"] < -30
    assert r["after"]["smallest_margin"] >= 6 and r["keeps_the_reserve"]
    assert r["values"]["stages"] * r["values"]["c_y"] <= 47e-9
    points = jouleon.emc_trade_off(project=project, r_g_on=[5, 20])["points"]
    fast, slow = (p["result"] for p in points)
    assert slow["p_devices"] > fast["p_devices"]
    with pytest.raises(ValueError, match="c_y_max"):
        jouleon.emc_filter_design(project=project)


def test_radiated_emission_of_a_cable():
    cable = dict(name="DC input", type="cable", length=1.0)
    r = jouleon.radiated_emission(sources=[cable], limits=["fcc15-class-b-3m"], max_rows=100)
    at_3_m = r["setups"][1]
    assert at_3_m["distance"] == 3 and at_3_m["sources"][0]["field"] is None
    allowed = at_3_m["sources"][0]["allowed_current"][0]
    # Ott, Electromagnetic Compatibility Engineering, 11.7: about 5 µA (14 dBµA) on 1 m near 50 MHz.
    row = min(allowed["rows"], key=lambda p: abs(p["f"] - 50e6))
    assert abs(row["low"] - 14) < 6
    # With this current the smallest margin is that of the allowed current: 0 dB at its frequency.
    cable["current"] = dict(f=[30e6, 300e6], level=[allowed["smallest"]["low"]] * 2)
    r = jouleon.radiated_emission(sources=[cable], limits=["fcc15-class-b-3m"])
    worst = r["setups"][1]["sources"][0]["margins"][0]["worst"][0]
    assert abs(worst["margin"]) < 1e-6
    assert any("estimate" in n for n in r["notes"])
    with pytest.raises(ValueError, match="sources"):
        jouleon.radiated_emission()


def test_signal_analysis_of_a_rectifier():
    # Smooth direct current of 10 A: square wave at the mains (Mohan, Power Electronics, 5-3).
    spice = (
        "rectifier\nV1 a 0 SIN(0 325 50)\nD1 a p DI\nD2 0 p DI\nD3 m a DI\nD4 m 0 DI\n"
        "I1 p m 10\n.model DI D(RON=1m)\n.end\n"
    )
    r = jouleon.signal_analysis(
        schematic=jouleon.schematic_create(spice=spice)["schematic"],
        t_stop=0.06,
        dt_max=2e-5,
        phases=[dict(v="V(a)", i="-I(V1)")],
        limit="iec61000-3-2-class-a",
    )
    phase = r["phases"][0]
    assert math.isclose(phase["power"]["power_factor"], 2 * math.sqrt(2) / math.pi, rel_tol=5e-3)
    third = phase["comparison"]["orders"][1]
    want = 2 * math.sqrt(2) / math.pi * 10 / 3
    assert third["order"] == 3 and math.isclose(third["current"], want, rel_tol=5e-3)
    assert third["limit"] == 2.30 and third["margin"] < 0
    assert any("not measured" in n for n in r["notes"])


def test_stray_field_of_two_wires():
    r = jouleon.field2d_stray_field(
        template="two_wire",
        geometry=dict(radius=1e-3, distance=10e-3),
        materials=dict(sigma=5.8e7),
        frequency=0,
        current_peak=10,
        **{"from": [20e-3, 0], "to": [40e-3, 0]},
        line_points=2,
    )
    mu_0 = 1.25663706212e-6
    for p, x in zip(r["line"], (20e-3, 40e-3)):
        b = mu_0 * 10 / (2 * math.pi) * (1 / (x - 5e-3) - 1 / (x + 5e-3))
        assert math.isclose(p["b_abs_t"], b, rel_tol=0.02)


@pytest.mark.parametrize("case", _active("circuit_frequency_response"), ids=lambda c: c["id"])
def test_circuit_frequency_response_reference_cases(case):
    _check_expected(case, jouleon.circuit_frequency_response(**case["input"]))


@pytest.mark.parametrize("case", _active("circuit_losses"), ids=lambda c: c["id"])
def test_circuit_losses_reference_cases(case):
    _check_expected(case, jouleon.circuit_losses(**case["input"]))


def test_nonlinear_characteristic_in_a_transient():
    # 100 µH that loses 30 % at 20 A: the characteristic says 70 µH there, and an inductor at a
    # constant voltage reaches the flux linkage V·t, whatever its characteristic is.
    saturation = {"type": "soft_knee", "i_sat": 20.0, "drop": 0.3, "l_min": 5e-6}
    r = jouleon.nonlinear_characteristic(l=100e-6, saturation=saturation, up_to=60.0, points=601)
    i, psi, l_inc = (r["table"][k] for k in ("i", "psi", "l_incremental"))
    k = min(range(len(i)), key=lambda k: abs(i[k] - 20.0))
    assert math.isclose(l_inc[k], 70e-6, rel_tol=0.02)
    circuit = {
        "elements": [
            {"kind": "voltage_source", "name": "V1", "nodes": ["a", "0"], "v": 10.0},
            {"kind": "inductor", "name": "L1", "nodes": ["a", "0"], "l": 100e-6, "saturation": saturation},
        ]
    }
    run = jouleon.transient_simulate(circuit=circuit, t_stop=200e-6, dt_max=1e-6, probes=[])
    end = run["final_state"]["L1"]
    assert end > 20.0
    at = next(k for k in range(1, len(i)) if i[k] >= end)
    share = (end - i[at - 1]) / (i[at] - i[at - 1])
    assert math.isclose(psi[at - 1] + share * (psi[at] - psi[at - 1]), 10.0 * 200e-6, rel_tol=1e-3)


def test_propose_schematic_is_unconfirmed_and_names_what_to_check():
    # A 10 V source with a resistor; the writing at R1 is no value, no ground is drawn.
    drawing = dict(
        image_width=400,
        image_height=300,
        parts=[
            {"name": "V1", "kind": "voltage_source", "box": [50, 100, 90, 200], "first_pin": "top", "text": "10V"},
            {"name": "R1", "kind": "resistor", "box": [300, 100, 330, 200], "text": "?k"},
        ],
        nets=[["V1.plus", "R1.a"], ["V1.minus", "R1.b"]],
    )
    r = jouleon.propose_schematic(**drawing)
    assert r["status"] == "unconfirmed" and r["saved"] is False
    assert (r["parts"][0]["value"], r["parts"][0]["value_source"]) == (10.0, "read")
    # A starting value is marked as one.
    assert r["parts"][1]["value_source"] == "default"
    codes = {i["code"] for i in r["issues"]}
    assert "no_ground" in codes and "value_missing" in codes
    # With the ground the user names, the schematic goes into the other tools.
    r = jouleon.propose_schematic(**drawing, ground="V1.minus")
    assert "no_ground" not in {i["code"] for i in r["issues"]}
    nodes = jouleon.schematic_to_netlist(schematic=r["schematic"])["nodes"]
    assert len(nodes) == 1  # V1.plus to R1.a; ground is not listed
