"""Run the 7 evaluation queries through the agent and save transcripts + metrics.

Usage:
    python run_queries.py                       # auto: pick a provider with an API key, else offline
    python run_queries.py --provider gemini     # real LLM (needs GOOGLE_API_KEY)
    python run_queries.py --provider anthropic  # real LLM (needs ANTHROPIC_API_KEY)
    python run_queries.py --provider offline    # deterministic planner (no API key)

Free-tier friendly: waits between queries and retries automatically on
rate-limit (429 / RESOURCE_EXHAUSTED) errors. Results are saved after every
query, so a crash never loses finished work.
"""
import argparse
import json
import re
import time
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver

from agent import build_graph
from agent.llm import get_llm

ROOT = Path(__file__).resolve().parent
QUERIES = [
    ("Q1", "Load data/sales.csv and give me an overview of the dataset.", ["load_csv", "describe_data"]),
    ("Q2", "Which region has the highest total revenue, and what share of the total is it?", ["run_python"]),
    ("Q3", "Plot the monthly total revenue over time as a line chart.", ["create_plot"]),
    ("Q4", "Compute the correlation between marketing_spend and revenue and show a scatter plot.",
     ["run_python", "create_plot"]),
    ("Q5", "Compare the average revenue per product by region as a bar chart and tell me the best combination.",
     ["run_python", "create_plot"]),
    ("Q6", "What was the month-over-month revenue growth over the last 6 months?", ["run_python"]),
    ("Q7", "Now show the top 3 months by revenue.", ["run_python"]),  # follow-up: tests memory
]


def is_rate_limit(exc):
    msg = str(exc)
    return "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower() or "rate limit" in msg.lower()


def suggested_delay(exc, default):
    """Use the server's retryDelay (e.g. '5s') if present, else the default."""
    m = re.search(r"retryDelay'?\"?\s*:\s*'?\"?(\d+(?:\.\d+)?)s", str(exc))
    return max(float(m.group(1)) + 2, default) if m else default


def invoke_with_retry(graph, payload, cfg, tries=8):
    """Call the graph; on a rate-limit error, wait and resume from the saved checkpoint."""
    for attempt in range(tries):
        try:
            # First attempt sends the question; retries resume from where the graph stopped
            # (MemorySaver kept the state), so finished tool calls are not repeated.
            return graph.invoke(payload if attempt == 0 else None, cfg)
        except Exception as e:
            if not is_rate_limit(e):
                raise
            wait = suggested_delay(e, 20 * (attempt + 1))
            print(f"  rate limit hit, waiting {wait:.0f}s (retry {attempt + 1}/{tries})...", flush=True)
            time.sleep(wait)
    raise RuntimeError("Still rate-limited after several retries. Wait a few minutes and rerun.")


def write_outputs(results, provider, model=None):
    out_dir = ROOT / "outputs"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps({"provider": provider, "model": model, "results": results}, indent=2))
    md = [f"# Sample interactions (provider: {provider})\n"]
    for r in results:
        md.append(f"## {r['id']}: {r['query']}\n")
        for s in r["steps"]:
            payload = json.dumps(s["args"]) if s["type"] == "tool_call" else s["content"][:400].replace("\n", " | ")
            md.append(f"- **{s['type']}** `{s['tool']}`: {payload}")
        md.append(f"\n**Final answer:**\n\n{r['final_answer']}\n")
    (out_dir / "transcripts.md").write_text("\n".join(md))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="auto")
    ap.add_argument("--model", default=None)
    ap.add_argument("--pause", type=float, default=45,
                    help="seconds to wait between queries for real providers (default 45)")
    args = ap.parse_args()

    llm, provider = get_llm(args.provider, args.model)
    model = getattr(llm, "model", None) or getattr(llm, "model_name", None)
    graph = build_graph(llm, checkpointer=MemorySaver())
    cfg = {"configurable": {"thread_id": "assignment-3"}, "recursion_limit": 25}
    results = []
    for i, (qid, query, expected) in enumerate(QUERIES):
        t0 = time.time()
        out = invoke_with_retry(graph, {"messages": [HumanMessage(content=query)]}, cfg)
        elapsed = time.time() - t0
        msgs = out["messages"]
        start = max(i2 for i2, m in enumerate(msgs) if isinstance(m, HumanMessage))
        steps, tools_used = [], []
        for m in msgs[start + 1:]:
            if isinstance(m, AIMessage) and m.tool_calls:
                for tc in m.tool_calls:
                    tools_used.append(tc["name"])
                    steps.append({"type": "tool_call", "tool": tc["name"], "args": tc["args"]})
            elif isinstance(m, ToolMessage):
                steps.append({"type": "tool_result", "tool": m.name, "content": m.content})
        final = msgs[-1].content
        if isinstance(final, list):
            final = " ".join(b.get("text", "") for b in final if isinstance(b, dict))
        plots = [s["content"].split("saved to ")[1].split(" (")[0] for s in steps
                 if s["type"] == "tool_result" and s["content"].startswith("Plot saved")]
        results.append({"id": qid, "query": query, "expected_tools": expected, "tools_used": tools_used,
                        "tool_match": all(t in tools_used for t in expected),
                        "tool_errors": sum(1 for s in steps if s["type"] == "tool_result" and s["content"].startswith("ERROR")),
                        "steps": steps, "final_answer": final, "plots": plots,
                        "latency_s": round(elapsed, 2), "llm_calls": len(tools_used) and
                        sum(1 for m in msgs[start + 1:] if isinstance(m, AIMessage))})
        print(f"{qid} | tools={tools_used} | match={results[-1]['tool_match']} | "
              f"errors={results[-1]['tool_errors']} | {elapsed:.2f}s", flush=True)

        # Save after every query so nothing is lost if a later query fails
        write_outputs(results, provider, model)

        # Pause between queries to stay under free-tier limits (not needed offline)
        if provider != "offline" and i < len(QUERIES) - 1:
            time.sleep(args.pause)

    print(f"Saved outputs/results.json and outputs/transcripts.md (provider={provider})")


if __name__ == "__main__":
    main()
