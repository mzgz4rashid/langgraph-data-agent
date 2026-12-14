"""Build docs/report.pdf from outputs/results.json, docs/*.png and the source code."""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "outputs" / "results.json").read_text())
PROVIDER, RES = DATA["provider"], DATA["results"]

# ===================== FILL THESE IN BEFORE SUBMITTING =====================
GITHUB = "https://github.com/mzgz4rashid/langgraph-data-agent"
MEMBERS = [("Rashid Aman", "624685"),
           ("Sibtain Ali Tariq]", "624686")]
# Exact model used for the run. results.json records it automatically for runs made with the
# current run_queries.py; this fallback is used for older results files. Verify it is correct.
MODEL_FALLBACK = "gemini-3.5-flash-lite"
# Optional: if your course requires it, write a short disclosure of AI assistance here
# (it is printed on the cover and in the references). Leave "" to omit.
AI_DISCLOSURE = ""
# ===========================================================================
MODEL = DATA.get("model") or MODEL_FALLBACK

ss = getSampleStyleSheet()
B = ParagraphStyle("B", parent=ss["BodyText"], fontName="Times-Roman", fontSize=10.5, leading=14.5,
                   alignment=TA_JUSTIFY, spaceAfter=6)
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=15, spaceBefore=12,
                    spaceAfter=6, textColor=colors.HexColor("#1e3a5f"))
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=12, spaceBefore=8,
                    spaceAfter=4, textColor=colors.HexColor("#1e3a5f"))
CAP = ParagraphStyle("CAP", parent=B, fontSize=9, leading=11, alignment=TA_CENTER, textColor=colors.HexColor("#334155"))
CODE = ParagraphStyle("CODE", fontName="Courier", fontSize=7, leading=8.6, backColor=colors.HexColor("#f1f5f9"),
                      borderPadding=4, leftIndent=4, spaceAfter=8)
CELL = ParagraphStyle("CELL", parent=B, fontSize=8.5, leading=10.5, alignment=0, spaceAfter=0)
CELLB = ParagraphStyle("CELLB", parent=CELL, fontName="Helvetica-Bold")
TITLE = ParagraphStyle("TITLE", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=22, leading=27,
                       textColor=colors.HexColor("#1e3a5f"))


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def P(t, s=B):
    return Paragraph(t, s)


def code(text, maxlines=40):
    lines = [(l if len(l) <= 100 else l[:97] + "...") for l in text.rstrip().splitlines()][:maxlines]
    return Preformatted("\n".join(lines), CODE)


def img(path, width_cm, caption=None):
    path = ROOT / path
    w, h = ImageReader(str(path)).getSize()
    width = width_cm * cm
    items = [Image(str(path), width=width, height=width * h / w)]
    if caption:
        items.append(P(caption, CAP))
    return KeepTogether(items + [Spacer(1, 6)])


def table(rows, widths, header=True):
    data = [[c if not isinstance(c, str) else P(esc(c), CELLB if (header and i == 0) else CELL) for c in r]
            for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#94a3b8")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbeafe")))
    t.setStyle(TableStyle(st))
    return t


def src(rel, start, end=None):
    text = (ROOT / rel).read_text()
    i = text.index(start)
    j = text.index(end, i) if end else len(text)
    return text[i:j]


def footer(c, d):
    c.saveState(); c.setFont("Helvetica", 8); c.setFillColor(colors.HexColor("#64748b"))
    c.drawString(2 * cm, 1.2 * cm, "SE-860 Assignment 3 - Multi-Tool AI Agent Using LangGraph")
    c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {d.page}"); c.restoreState()


offline = PROVIDER == "offline"
n = len(RES)
acc = sum(r["tool_match"] for r in RES) / n * 100
errs = sum(r["tool_errors"] for r in RES)
avg_lat = sum(r["latency_s"] for r in RES) / n
avg_calls = sum(len(r["tools_used"]) for r in RES) / n
clean = sum(1 for r in RES if r["tool_errors"] == 0)
observations = []
for r in RES:
    if r["tool_errors"]:
        errs_txt = [s["content"] for s in r["steps"] if s["type"] == "tool_result" and s["content"].startswith("ERROR")]
        observations.append(P(
            f"<b>Observed failure and recovery ({r['id']}).</b> A tool returned: <font face='Courier'>"
            f"{esc(errs_txt[0][:110])}</font> The model had loaded the data as 'sales' in Q1 but later called "
            "<font face='Courier'>create_plot</font> without a dataset name, so the tool fell back to its default "
            "name 'data'. Because the tool returned the error as text instead of raising, the model read it, "
            "reloaded the file under that name and repeated the call successfully. The run also contains one "
            "redundant <font face='Courier'>run_python</font> call that printed nothing. This is the intended "
            "error-handling path working, but it also shows that the tool defaults interact badly with a "
            "model-chosen dataset name (see Section 5.2)."))

S = []
# ---------------- cover ----------------
S += [Spacer(1, 2.5 * cm), P("Military College of Signals, NUST", ParagraphStyle("c", parent=CAP, fontSize=13)),
      P("MS Software Engineering (MSSE33) - Fall 2026", CAP), Spacer(1, 1.2 * cm),
      P("Design and Implementation of a Multi-Tool AI Agent Using LangGraph", TITLE), Spacer(1, 0.6 * cm),
      P("Advanced Software Engineering (SE-860) - Assignment No. 3 - Technical Report",
        ParagraphStyle("c2", parent=CAP, fontSize=12)), Spacer(1, 1.5 * cm)]
S.append(table([["Group members", "Registration No."]] + [list(m) for m in MEMBERS], [9, 6]))
S += [Spacer(1, 0.8 * cm), P(f"Submission date: 14 December 2026<br/>Source code: {esc(GITHUB)}", CAP),
      Spacer(1, 0.6 * cm)]
if offline:
    S.append(P("<b>Execution mode:</b> the results in this edition were produced with the deterministic "
               "offline planner (no LLM). See Section 3.1.", CAP))
else:
    S.append(P(f"<b>Execution mode:</b> LLM provider = {esc(PROVIDER)}, model = {esc(MODEL)}.", CAP))
if AI_DISCLOSURE:
    S.append(P(f"<i>{esc(AI_DISCLOSURE)}</i>", CAP))
S.append(PageBreak())

# ---------------- 1 intro ----------------
S += [P("1. Introduction and Goal of the Agent", H1),
      P("Agentic AI systems let a language model decide <i>which</i> external capability to use, observe the "
        "result and continue until a task is solved. LangGraph models such a system as a stateful graph: "
        "nodes are functions (an LLM call, a tool executor), edges define control flow, and a shared state "
        "object carries the conversation between steps. This assignment designs, implements and evaluates a "
        "multi-tool agent on that framework."),
      P("<b>Goal / use case.</b> We built a <b>Data-Science Helper Agent</b>. A user asks questions about a "
        "tabular dataset in plain English (for example 'which region earns the most?' or 'is marketing spend "
        "correlated with revenue? plot it'). The agent loads the data, profiles it, runs pandas computations "
        "and draws charts, chaining tools when a question needs several steps, then answers with the numbers "
        "the tools returned. The demo dataset is a reproducible synthetic sales table "
        "(288 rows: 24 months x 4 regions x 3 products; columns date, region, product, units, unit_price, "
        "revenue, marketing_spend)."),
      P("<b>Requirements covered.</b> One LLM node; four tool nodes configured through <font face='Courier'>"
        "ToolNode</font>; graph state as <font face='Courier'>TypedDict</font> with <font face='Courier'>"
        "add_messages</font>; tools bound via <font face='Courier'>.bind_tools()</font>; seven test queries "
        "(minimum five); visualizations; a GitHub repository; and this report.")]

# ---------------- 2 methodology ----------------
S += [P("2. Methodology", H1), P("2.1 LangGraph structure: nodes and edges", H2),
      P("The compiled graph has two nodes and four edges. After the LLM node runs, <font face='Courier'>"
        "tools_condition</font> inspects the last message: if it contains tool calls the flow goes to the "
        "tool node, otherwise it ends. The tool node always returns to the LLM so results can be interpreted "
        "or further tools requested. This generalises the minimum pattern START -> LLM -> Tool Node -> END "
        "into a loop that supports multi-step reasoning."),
      table([["Element", "Type", "Role"],
             ["llm", "Node (LLM)", "Chat model with tools bound via .bind_tools(); prepends the system prompt "
                                   "and returns an AIMessage (text and/or tool_calls)."],
             ["tools", "Node (ToolNode)", "Executes every tool call in the last AIMessage and appends "
                                          "ToolMessages with the results."],
             ["START -> llm", "Edge", "Entry point."],
             ["llm -> tools / END", "Conditional edge", "tools_condition: 'tools' if tool_calls exist, else END."],
             ["tools -> llm", "Edge", "Feeds tool results back to the model."]], [3.6, 3.2, 9.2]),
      Spacer(1, 6), img("docs/graph.png", 11, "Figure 1. LangGraph workflow (nodes and edges)."),
      P("2.2 Tools used", H2),
      table([["Tool", "Purpose", "Key arguments", "Implementation"],
             ["load_csv", "Load a CSV into a named in-memory registry; parse date columns.", "path, name",
              "pandas.read_csv"],
             ["describe_data", "Shape, missing values, numeric statistics, categories, date range.", "name",
              "pandas describe"],
             ["run_python", "Run a short pandas/numpy snippet and return printed output.", "code, name",
              "exec with restricted builtins and a blocklist"],
             ["create_plot", "Create line, bar, scatter, hist or box charts and save a PNG.",
              "kind, x, y, group_by, agg, title", "matplotlib"]], [2.8, 6.2, 3.6, 3.4]),
      Spacer(1, 4),
      P("All tools return error strings instead of raising, so the model sees the problem in the next step and "
        "can correct its call. Tool docstrings are the descriptions the LLM reads when choosing a tool."),
      P("2.3 State management", H2),
      P("The state is a <font face='Courier'>TypedDict</font> with a single key, <font face='Courier'>messages"
        "</font>, annotated with the <font face='Courier'>add_messages</font> reducer. A reducer defines how "
        "a node's returned update is merged into the state: here new messages are appended (and merged by id) "
        "rather than replacing the list. Every HumanMessage, AIMessage and ToolMessage therefore stays in the "
        "history, which is what the LLM sees on each call. The graph is compiled with a "
        "<font face='Courier'>MemorySaver</font> checkpointer; all queries run on one <font face='Courier'>"
        "thread_id</font>, so follow-up questions (Q7) reuse earlier context. Large DataFrames are kept in a "
        "registry outside the state so they are not serialised into the prompt."),
      P("2.4 System architecture", H2),
      img("docs/architecture.png", 15.5, "Figure 2. System architecture."),
      img("docs/message_flow.png", 14.5, "Figure 3. Message passing between user, LLM node, ToolNode and tools.")]

# ---------------- 3 results ----------------
S += [P("3. Results", H1), P("3.1 Experimental setup", H2)]
if offline:
    S.append(P("<b>Important - execution mode.</b> The runs below used the deterministic offline planner "
               "(<font face='Courier'>agent/offline_model.py</font>), a rule-based stand-in that emits "
               "predefined tool calls and a templated final answer. The graph, state, memory, tool execution, "
               "numbers and plots are all genuine, but the <i>selection</i> of tools is rule-driven, so the "
               "tool-selection accuracy below is not evidence of LLM reasoning quality. Re-running "
               "<font face='Courier'>python run_queries.py --provider anthropic</font> and "
               "<font face='Courier'>python build_report.py</font> regenerates this report with a real model."))
else:
    S.append(P(f"The runs used the LLM provider <b>{esc(PROVIDER)}</b> (model <font face='Courier'>"
               f"{esc(MODEL)}</font>, free tier) with temperature 0. Tool selection, tool arguments and the "
               "wording of every answer were produced by the model; the tools themselves are ordinary Python "
               "functions. The free tier allows 15 requests per minute, so the script pauses between queries "
               "and retries on rate-limit errors; the pauses are outside the per-query timer, so the latency "
               "figures below are model plus tool time only."))
S.append(P("Queries Q1-Q7 were run in order on a single conversation thread. Q7 is a deliberate follow-up that "
           "does not mention the dataset. Note that it is only a partial test of memory: the DataFrames live in "
           "a process-wide registry and 'data' is the default dataset name, so the tools would still find the "
           "data even without the earlier messages (see Section 5.2)."))

S.append(P("3.2 Sample interactions", H2))
for r in RES:
    block = [P(f"<b>{r['id']}.</b> {esc(r['query'])}", B)]
    calls = []
    for s in r["steps"]:
        if s["type"] == "tool_call":
            a = json.dumps(s["args"])
            calls.append(f"CALL   {s['tool']}({a[:150] + ('...' if len(a) > 150 else '')})")
        else:
            first = s["content"].replace("\n", " | ")
            calls.append(f"RESULT {first[:150] + ('...' if len(first) > 150 else '')}")
    block.append(code("\n".join(calls), 12))
    block.append(P("<b>Final answer:</b>", CELL))
    block.append(code(r["final_answer"], 14))
    S.append(KeepTogether(block))
    for pth in r["plots"]:
        S.append(img(pth, 11.5, f"Figure: {r['id']} - {Path(pth).name} (generated by create_plot)."))

S += [P("3.3 Evaluation and visualizations", H2),
      table([["Query", "Expected tools", "Tools used", "All expected used", "Tool errors", "Latency (s)"]] +
            [[r["id"], ", ".join(r["expected_tools"]), ", ".join(r["tools_used"]),
              "yes" if r["tool_match"] else "no", str(r["tool_errors"]), str(r["latency_s"])] for r in RES],
            [1.4, 3.8, 4.6, 2.2, 1.8, 2.2]),
      Spacer(1, 6),
      P(f"Across {n} queries: tool-selection accuracy {acc:.0f}% (fraction of queries in which every expected "
        f"tool was called), {clean} of {n} queries finished with no tool error, {errs} tool error(s) in total, "
        f"mean {avg_calls:.1f} tool calls per query and mean latency {avg_lat:.2f} s"
        + (" (no network or model latency: offline planner)." if offline else " (model plus tool time).")),
      *observations,
      img("docs/metrics.png", 14.5, "Figure: tool calls and latency per query.")]

# ---------------- 4 code ----------------
S += [P("4. Code Explanation (Key Components)", H1),
      P("<b>State.</b> One key with the append reducer:"), code(src("agent/state.py", "class AgentState")),
      P("<b>Graph construction.</b> The LLM is bound to the tools once; the node prepends the system prompt; "
        "<font face='Courier'>ToolNode</font> executes calls; <font face='Courier'>tools_condition</font> "
        "routes."),
      code(src("agent/graph.py", "def build_graph")),
      P("<b>Tool definition.</b> The <font face='Courier'>@tool</font> decorator derives the JSON schema from the "
        "type hints and the description from the docstring, which is what the model sees. Example: "
        "<font face='Courier'>load_csv</font>."),
      code(src("agent/tools.py", "@tool\ndef load_csv", "@tool\ndef describe_data")),
      P("<b>Guarded code execution.</b> <font face='Courier'>run_python</font> rejects dangerous constructs "
        "before running the snippet with a small whitelist of builtins and returns exceptions as text:"),
      code(src("agent/tools.py", "_BLOCKED = ", "@tool\ndef run_python")),
      P("<b>Provider switch.</b> <font face='Courier'>get_llm()</font> returns a Gemini or Groq chat model "
        "(both have free tiers), an Anthropic or OpenAI model, or the offline test planner, depending on the "
        "provider flag or the API key found, so the same graph code runs unchanged with any of them. "
        "The results in this report come from the Gemini provider.")]

# ---------------- 5 discussion ----------------
S += [P("5. Discussion", H1), P("5.1 Strengths", H2),
      P("&bull; <b>Modular design:</b> tools, state, graph and provider are separate modules; adding a tool means "
        "writing one decorated function and adding it to <font face='Courier'>TOOLS</font>.<br/>"
        "&bull; <b>Multi-step reasoning:</b> the tools-to-LLM loop lets the agent chain calls (for example "
        "compute a correlation, then plot it) and use earlier outputs.<br/>"
        "&bull; <b>Self-correction support:</b> errors come back as ToolMessages the model can read, instead of "
        "crashing the graph.<br/>"
        "&bull; <b>Stateful conversation:</b> the checkpointer lets follow-ups such as Q7 work without "
        "reloading data.<br/>"
        "&bull; <b>Reproducible and testable:</b> a seeded dataset, unit tests for the tools and for the graph "
        "wiring (using a deterministic offline stand-in model in the tests only) make the pipeline checkable "
        "without network access."),
      P("5.2 Limitations", H2),
      P("&bull; <b>Small evaluation:</b> seven queries on one synthetic dataset do not measure robustness; "
        "tool-selection accuracy only checks that expected tools were called, not that the final answer is "
        "correct." + (" With the offline planner it also reflects the hand-written rules, not model "
                      "behaviour." if offline else "") + "<br/>"
        "&bull; <b>Weak sandbox:</b> the regex blocklist plus restricted builtins is not a security boundary and "
        "has no timeout or memory limit; untrusted users need a container or subprocess sandbox.<br/>"
        "&bull; <b>Global registry:</b> DataFrames live in process-wide memory, which is not safe for concurrent "
        "users and is lost on restart. It also means the Q7 follow-up would work even without conversation "
        "memory, so Q7 does not by itself prove that memory is used.<br/>"
        "&bull; <b>Fragile tool defaults:</b> every tool defaults to the dataset name 'data', but the model may "
        "load a file under another name (Q1 used 'sales'). This caused the one tool error in the run. A safer "
        "design would default to the most recently loaded dataset.<br/>"
        "&bull; <b>One model, one run:</b> results come from a single free-tier model at temperature 0 and a "
        "single run per query, so they say little about variance across runs or models.<br/>"
        "&bull; <b>In-memory checkpointer:</b> conversation memory is not persisted.<br/>"
        "&bull; <b>Single data source:</b> only local CSV files are supported; no live APIs or web search."),
      P("5.3 Potential improvements", H2),
      P("&bull; Replace the in-process executor with a sandboxed subprocess or container with timeouts.<br/>"
        "&bull; Use a persistent checkpointer (SQLite/Postgres) and per-session dataset storage.<br/>"
        "&bull; Add tools: SQL database access, a web or documentation search API, statistical tests, "
        "forecasting.<br/>"
        "&bull; Add human-in-the-loop approval before executing generated code, and streaming output.<br/>"
        "&bull; Build a larger benchmark with reference answers and automatic or LLM-judge scoring; add "
        "tracing (for example LangSmith) to inspect failures.<br/>"
        "&bull; Split into a supervisor and specialist sub-agents (analysis, visualisation) for larger tasks.")]

S += [P("6. Conclusion", H1),
      P("We implemented a LangGraph agent with one LLM node, a ToolNode holding four tools, an "
        "append-reducer message state and checkpointed memory, and ran seven queries covering profiling, "
        "aggregation, correlation, plotting and a follow-up question. The model selected the expected tools in "
        f"every query; {clean} of {n} queries had no tool errors, and the one error (Q3) was corrected by the "
        "model itself after reading the error message. The plots shown above were produced by the tools. "
        "The main next steps are making the tool defaults robust, a stronger sandbox, and a larger evaluation "
        "across several models and repeated runs."
        if not offline else
        "We implemented a LangGraph agent with one LLM node, a ToolNode holding four tools, an "
        "append-reducer message state and checkpointed memory, and ran seven queries covering profiling, "
        "aggregation, correlation, plotting and a memory-dependent follow-up. The graph, tools and plots "
        f"worked end to end with {errs} tool errors. Because this edition used the offline planner, the "
        "evaluation of LLM reasoning remains to be done by re-running with a real model.")]

S += [P("References", H1)]
REFS = [
    "LangChain, \"LangGraph documentation,\" https://langchain-ai.github.io/langgraph/ (accessed Dec. 2026).",
    "LangChain, \"LangChain Python documentation: tools and tool calling,\" https://python.langchain.com/.",
    "S. Yao et al., \"ReAct: Synergizing reasoning and acting in language models,\" in Proc. ICLR, 2023, "
    "arXiv:2210.03629.",
    "T. Schick et al., \"Toolformer: Language models can teach themselves to use tools,\" in Proc. NeurIPS, "
    "2023, arXiv:2302.04761.",
    "Google, \"Gemini API: function calling,\" https://ai.google.dev/gemini-api/docs/function-calling.",
    "S. Russell and P. Norvig, Artificial Intelligence: A Modern Approach, 4th ed. Pearson, 2020.",
    "W. McKinney, \"Data structures for statistical computing in Python,\" in Proc. 9th Python in Science "
    "Conf. (SciPy), 2010, pp. 56-61.",
    "J. D. Hunter, \"Matplotlib: A 2D graphics environment,\" Computing in Science & Engineering, vol. 9, "
    "no. 3, pp. 90-95, 2007.",
    "C. R. Harris et al., \"Array programming with NumPy,\" Nature, vol. 585, pp. 357-362, 2020.",
]
for i, r in enumerate(REFS, 1):
    S.append(P(f"[{i}] {esc(r)}", ParagraphStyle("ref", parent=B, fontSize=9.5, leading=12, leftIndent=18,
                                               firstLineIndent=-18, alignment=0)))

S += [P("Appendix A. Reproducing the results", H1),
      code("pip install -r requirements.txt\n"
           "export GOOGLE_API_KEY=...               # Windows PowerShell: $env:GOOGLE_API_KEY=\"...\"\n"
           "python run_queries.py --provider gemini\n"
           "python make_diagrams.py && python build_report.py\n"
           "python -m pytest -q tests")]

doc = SimpleDocTemplate(str(ROOT / "docs" / "report.pdf"), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                        topMargin=2 * cm, bottomMargin=2 * cm, title="LangGraph Multi-Tool AI Agent - SE-860 A3",
                        author="MSSE33 Group")
doc.build(S, onFirstPage=lambda c, d: None, onLaterPages=footer)
print("Wrote docs/report.pdf")
