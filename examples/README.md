# Python examples

Need the `jouleon` package in the active environment (see
[README.md](../README.md)):

```bash
maturin develop --release
python examples/sweep_f_sw.py --f-sw 100e3 200e3 400e3
python examples/evaluate_project.py tests/shared/examples/claude-code/projects/b6-shared-heatsink.jouleon
python examples/claude_agent.py --dry-run
python examples/c_controller/pi_buck.py
pytest examples
```

[`c_controller`](c_controller/) runs a buck converter in closed loop with a digital controller
written in C (or in Python). The desktop app carries a copy of this folder
(`app/assets/examples/c-controller/` of jouleon-app, compared by `scripts/test-data.sh` of the
umbrella repo), so change both.

`claude_agent.py` without `--dry-run` sends the question, the tool list and every tool result
to the Anthropic API. That is opt-in: it needs `pip install anthropic` and an API key in the
environment variable `ANTHROPIC_API_KEY` (never put a key in a file of this repository). The
model only selects tools and arguments; failing tool calls go back to it as `tool_result` with
`is_error: true`. The script requests the server-side refusal fallback (`fallbacks: "default"`);
pass `--no-fallbacks` for a model or platform without it.

Sample output of the sweep (default operating point = reference case
`topology/buck-48v-12v-20a-si`; the 200 kHz row equals that case's expected values):

```text
f_sw_hz,duty,high_side_conduction_w,high_side_switching_w,high_side_t_j_c,low_side_conduction_w,low_side_switching_w,low_side_t_j_c,total_w,efficiency_switches_only
100000.0,0.25,0.4732271735148142,3.7632000000000003,50.59106793360732,1.3590552949481514,0.0,43.397638223558545,5.595482468462967,0.9772166718531499
200000.0,0.25,0.49984432262494605,7.526400000000001,60.06561080622187,1.3590552949481514,0.0,43.397638223558545,9.385299617573098,0.9623662676510393
400000.0,0.25,0.5530786208452096,15.052800000000001,79.01469655145098,1.3590552949481514,0.0,43.397638223558545,16.964933915793363,0.9339795759006062
