"""Create architecture / graph / message-flow / metrics diagrams in docs/."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)
BLUE, GREEN, ORANGE, GREY, RED = "#dbeafe", "#dcfce7", "#ffedd5", "#f3f4f6", "#fee2e2"


def box(ax, x, y, w, h, text, fc=BLUE, fs=9, bold=False, ec="#334155"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=1.3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, p1, p2, text="", rad=0.0, color="#334155", ls="-", off=(0, 0.12), fs=8):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=14, lw=1.4, color=color,
                                 linestyle=ls, connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((p1[0] + p2[0]) / 2 + off[0], (p1[1] + p2[1]) / 2 + off[1], text, fontsize=fs,
                ha="center", color=color)


def architecture():
    fig, ax = plt.subplots(figsize=(11, 6.2)); ax.set_xlim(0, 11); ax.set_ylim(0, 6.2); ax.axis("off")
    ax.set_title("System architecture: multi-tool data-science agent (LangGraph)", fontsize=13, fontweight="bold")
    box(ax, 0.2, 2.6, 1.4, 1.0, "User\n(question)", GREY, bold=True)
    ax.add_patch(FancyBboxPatch((2.2, 0.9), 5.6, 4.6, boxstyle="round,pad=0.02,rounding_size=0.1",
                                fc="#f8fafc", ec="#64748b", lw=1.5, ls="--"))
    ax.text(5.0, 5.25, "LangGraph StateGraph (compiled with MemorySaver)", ha="center", fontsize=10, fontweight="bold")
    box(ax, 2.5, 3.2, 1.2, 0.8, "START", GREY)
    box(ax, 4.1, 2.9, 1.6, 1.4, "LLM node\n(bind_tools)\n+ system prompt", BLUE, bold=True)
    box(ax, 6.0, 2.9, 1.6, 1.4, "ToolNode\n(executes the\nrequested tools)", GREEN, bold=True)
    box(ax, 4.1, 1.1, 1.6, 0.8, "END", GREY)
    arrow(ax, (3.7, 3.6), (4.1, 3.6)); arrow(ax, (5.7, 3.9), (6.0, 3.9), "tool_calls", off=(0, 0.15))
    arrow(ax, (6.0, 3.3), (5.7, 3.3), "results", off=(0, -0.28))
    arrow(ax, (4.9, 2.9), (4.9, 1.9), "no tool call", off=(0.6, 0))
    box(ax, 2.5, 4.35, 1.5, 0.7, "State: messages\n(add_messages)", ORANGE, fs=8)
    arrow(ax, (1.6, 3.4), (2.5, 3.4), "HumanMessage", off=(0.0, 0.5), fs=7.5)
    arrow(ax, (4.1, 1.5), (0.9, 2.6), "AIMessage (final answer)", rad=0.0, off=(-0.5, -0.45), fs=7.5)
    # tools column
    tools = [("load_csv", 4.7), ("describe_data", 3.9), ("run_python", 3.1), ("create_plot", 2.3)]
    ax.text(9.4, 5.25, "Tools", ha="center", fontsize=10, fontweight="bold")
    for t, y in tools:
        box(ax, 8.5, y - 0.3, 1.8, 0.6, t, GREEN, fs=9)
        arrow(ax, (7.6, 3.6), (8.5, y), color="#16a34a", off=(0, 0))
    box(ax, 8.4, 0.7, 2.0, 0.9, "Data layer\nsales.csv -> DataFrame\nregistry; PNG plots", RED, fs=8)
    arrow(ax, (9.4, 2.0), (9.4, 1.6), color="#b91c1c")
    fig.tight_layout(); fig.savefig(DOCS / "architecture.png", dpi=170); plt.close(fig)


def graph_diagram():
    fig, ax = plt.subplots(figsize=(7.5, 4.4)); ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")
    ax.set_title("LangGraph workflow: nodes and edges", fontsize=12, fontweight="bold")
    box(ax, 0.3, 2.6, 1.4, 0.8, "__start__", GREY)
    box(ax, 3.0, 2.4, 1.8, 1.2, "llm", BLUE, bold=True, fs=11)
    box(ax, 6.2, 2.4, 1.8, 1.2, "tools", GREEN, bold=True, fs=11)
    box(ax, 3.2, 0.3, 1.4, 0.8, "__end__", GREY)
    arrow(ax, (1.7, 3.0), (3.0, 3.0), "edge", off=(0, 0.15))
    arrow(ax, (4.8, 3.3), (6.2, 3.3), "conditional:\ntool_calls?", off=(0, 0.2), ls="--")
    arrow(ax, (6.2, 2.7), (4.8, 2.7), "normal edge", off=(0, -0.35))
    arrow(ax, (3.9, 2.4), (3.9, 1.1), "conditional:\nno tool_calls", ls="--", off=(1.0, 0))
    ax.text(5.0, 5.2, "tools_condition routes: 'tools' if the AIMessage contains tool_calls, else END",
            ha="center", fontsize=8.5, style="italic")
    fig.tight_layout(); fig.savefig(DOCS / "graph.png", dpi=170); plt.close(fig)
    (DOCS / "graph.mmd").write_text(
        "graph TD;\n  START([__start__]) --> llm;\n  llm -. tool_calls .-> tools;\n"
        "  tools --> llm;\n  llm -. no tool_calls .-> END([__end__]);\n")


def message_flow():
    fig, ax = plt.subplots(figsize=(9, 5.6)); ax.set_xlim(0, 10); ax.set_ylim(0, 8); ax.axis("off")
    ax.set_title("Message passing (illustrative: correlation + scatter query on a fresh thread)", fontsize=12, fontweight="bold")
    xs = {"User": 1, "LLM node": 3.8, "ToolNode": 6.6, "Tools / DataFrame": 9}
    for n, x in xs.items():
        box(ax, x - 0.85, 7.0, 1.7, 0.6, n, BLUE, fs=8.5, bold=True)
        ax.plot([x, x], [0.3, 7.0], color="#94a3b8", lw=1, ls=":")
    steps = [("User", "LLM node", 6.5, "HumanMessage(query)"),
             ("LLM node", "ToolNode", 5.7, "AIMessage[tool_calls: load_csv]"),
             ("ToolNode", "Tools / DataFrame", 5.1, "load_csv(path)"),
             ("Tools / DataFrame", "LLM node", 4.5, "ToolMessage: 288 rows x 7 cols"),
             ("LLM node", "ToolNode", 3.8, "AIMessage[run_python(corr)]"),
             ("Tools / DataFrame", "LLM node", 3.1, "ToolMessage: r = 0.672"),
             ("LLM node", "ToolNode", 2.4, "AIMessage[create_plot(scatter)]"),
             ("Tools / DataFrame", "LLM node", 1.7, "ToolMessage: Plot saved (PNG)"),
             ("LLM node", "User", 0.9, "AIMessage (final answer, no tool_calls)")]
    for a, b, y, t in steps:
        arrow(ax, (xs[a], y), (xs[b], y), t, off=(0, 0.1), fs=7.5, color="#1d4ed8" if a == "User" or b == "User" else "#334155")
    ax.text(5, 0.05, "Every message is appended to state['messages'] by add_messages and checkpointed per thread_id.",
            ha="center", fontsize=8, style="italic")
    fig.tight_layout(); fig.savefig(DOCS / "message_flow.png", dpi=170); plt.close(fig)


def metrics():
    data = json.loads((ROOT / "outputs" / "results.json").read_text())
    res = data["results"]
    ids = [r["id"] for r in res]
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.8))
    axs[0].bar(ids, [len(r["tools_used"]) for r in res], color="#2b6cb0")
    axs[0].set_title("Tool calls per query"); axs[0].set_ylabel("tool calls"); axs[0].grid(axis="y", alpha=.3)
    axs[1].bar(ids, [r["latency_s"] for r in res], color="#38a169")
    axs[1].set_title(f"End-to-end latency (provider: {data['provider']})"); axs[1].set_ylabel("seconds")
    axs[1].grid(axis="y", alpha=.3)
    fig.tight_layout(); fig.savefig(DOCS / "metrics.png", dpi=170); plt.close(fig)


if __name__ == "__main__":
    architecture(); graph_diagram(); message_flow(); metrics()
    print("Diagrams written to docs/")
