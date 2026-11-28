#!/usr/bin/env python3
"""Ask Claude a power-electronics question and let it answer with Jouleon tools.

The script offers every Jouleon tool (``jouleon.tools()``: name, description, JSON input schema;
the same definitions as the built-in assistant and the MCP server) to the Claude API and runs a
tool-use loop: whenever the model asks for a tool, the script executes it locally with
``jouleon.call`` and sends the JSON result back. The model only chooses tools and arguments;
every number in the answer comes from Jouleon. A failing tool call goes back as a
``tool_result`` with ``is_error: true`` and the tool's message, so the model can correct it.

Cloud use is opt-in: running this script without ``--dry-run`` sends your question, the tool
list and every tool result to the Anthropic API. The API key is read only from the environment
variable ``ANTHROPIC_API_KEY`` (never from arguments or files). Needs the ``anthropic`` package
(``pip install anthropic``), which is imported only when the API is contacted.

``--dry-run`` prints the tool list exactly as it would be sent (JSON) and exits; it does not
import ``anthropic``, read the API key or open a network connection.

Examples::

    python claude_agent.py --dry-run
    export ANTHROPIC_API_KEY=...        # your own key, from your shell, not from a file in the repo
    python claude_agent.py "Losses of a 48 V to 12 V, 20 A buck at 200 kHz with two \
example-si-100v switches, 4 A ripple, 2 K/W per switch, 40 °C ambient?"
"""

import argparse
import json
import os
import sys

import jouleon

DEFAULT_MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = (
    "You are an assistant for power-electronics loss and thermal calculations. Take every number "
    "you report (losses, temperatures, resistances, inductances, efficiencies) from a Jouleon "
    "tool result. Never calculate, estimate, interpolate or round-trip values yourself; if a "
    "value is needed that no tool returns, say so. Tool arguments are SI units (V, A, W, Hz, "
    "K/W, m, S/m), temperatures in °C, as stated in each tool description. Name the tool that "
    "produced each number. Use only library parts that list_components returns."
)


def api_tools():
    """The Jouleon tools in the shape the Messages API expects (name, description, input_schema)."""
    return [
        {"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]}
        for t in jouleon.tools()
    ]


def run_tool(name, tool_input):
    """Execute one tool locally. Returns (content, is_error); content is the JSON text or the error."""
    try:
        result = jouleon.call(name, tool_input)
    except jouleon.ToolError as e:
        return str(e), True
    return json.dumps(result, ensure_ascii=False), False


def tool_results(content, log=sys.stderr):
    """Run every tool_use block of an assistant turn and return all tool_result blocks."""
    results = []
    for block in content:
        if getattr(block, "type", None) != "tool_use":
            continue
        print(f"[tool] {block.name} {json.dumps(block.input, ensure_ascii=False)}", file=log)
        text, is_error = run_tool(block.name, block.input)
        print(f"[{'error' if is_error else 'result'}] {text[:500]}", file=log)
        entry = {"type": "tool_result", "tool_use_id": block.id, "content": text}
        if is_error:
            entry["is_error"] = True
        results.append(entry)
    return results


def converse(question, model, max_turns, max_tokens, fallbacks):
    """Tool-use loop against the Claude API; returns the final answer text."""
    try:
        import anthropic  # optional dependency, only needed for a real API call
    except ImportError:
        raise SystemExit("the anthropic package is missing: pip install anthropic")

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("set ANTHROPIC_API_KEY in your environment (the key is read only from there)")

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    tools = api_tools()
    messages = [{"role": "user", "content": question}]
    extra = {}
    if fallbacks:
        # Server-side refusal fallback: the API picks a fallback model if the request is declined.
        extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}

    for _ in range(max_turns):
        try:
            response = client.beta.messages.create(
                model=model,
                max_tokens=max_tokens,
                system=SYSTEM_PROMPT,
                thinking={"type": "adaptive"},
                tools=tools,
                messages=messages,
                **extra,
            )
        except anthropic.AuthenticationError:
            raise SystemExit("the API rejected ANTHROPIC_API_KEY (401)")
        except anthropic.RateLimitError:
            raise SystemExit("rate limited by the API (429); try again later")
        except anthropic.APIStatusError as e:
            raise SystemExit(f"API error {e.status_code}: {e.message}")
        except anthropic.APIConnectionError as e:
            raise SystemExit(f"cannot reach the API: {e}")

        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            raise SystemExit(f"the model declined the request: {details}")
        if response.stop_reason == "max_tokens":
            raise SystemExit("the answer hit --max-tokens; raise it and try again")
        if response.stop_reason == "pause_turn":
            continue
        if response.stop_reason == "tool_use":
            messages.append({"role": "user", "content": tool_results(response.content)})
            continue
        return "\n".join(b.text for b in response.content if getattr(b, "type", None) == "text")

    raise SystemExit(f"no final answer after {max_turns} turns (--max-turns)")


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("question", nargs="?", help="the question for Claude")
    p.add_argument("--model", default=DEFAULT_MODEL, help=f"model id (default {DEFAULT_MODEL})")
    p.add_argument("--max-turns", type=int, default=20, help="maximum API round trips (default 20)")
    p.add_argument("--max-tokens", type=int, default=16000, help="max_tokens per request (default 16000)")
    p.add_argument(
        "--no-fallbacks",
        action="store_true",
        help="do not request the server-side refusal fallback (for models or platforms without it)",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="print the tool list as sent to the API and exit (no network, no API key needed)",
    )
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.dry_run:
        print(json.dumps(api_tools(), indent=2, ensure_ascii=False))
        return 0
    if not args.question:
        print("give a question, or use --dry-run", file=sys.stderr)
        return 2
    print(
        "Sending the question, the Jouleon tool list and tool results to the Anthropic API.",
        file=sys.stderr,
    )
    answer = converse(
        args.question, args.model, args.max_turns, args.max_tokens, not args.no_fallbacks
    )
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
