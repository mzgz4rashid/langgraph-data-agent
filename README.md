# Multi-Tool Data-Science Agent with LangGraph

SE-860 Advanced Software Engineering, Assignment 3 (MS SE, Military College of Signals, NUST).

A LangGraph agent that answers questions about a CSV dataset by chaining four tools:
`load_csv`, `describe_data`, `run_python` (sandboxed pandas) and `create_plot` (matplotlib).

![architecture](docs/architecture.png)

## Workflow

`START -> llm -> (tools -> llm)* -> END`. The LLM node has the tools bound with `.bind_tools()`;
`tools_condition` routes to the `ToolNode` when the reply contains tool calls, otherwise to `END`.
State is a `TypedDict` with `messages: Annotated[list, add_messages]`, and a `MemorySaver`
checkpointer keeps multi-turn memory per `thread_id`.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# set your free Gemini key (aistudio.google.com/apikey):
#   macOS/Linux: export GOOGLE_API_KEY=...      Windows PowerShell: $env:GOOGLE_API_KEY="..."
python data/generate_data.py   # recreates data/sales.csv (already included)
```

## Run

```bash
python run_queries.py --provider gemini      # real LLM, free tier (GOOGLE_API_KEY); ~7 min, pauses to respect rate limits
python run_queries.py --provider groq        # real LLM, free tier (GROQ_API_KEY)
python run_queries.py --provider anthropic   # real LLM, paid (ANTHROPIC_API_KEY)
python run_queries.py --provider offline     # no API key: deterministic rule-based planner
python make_diagrams.py                      # architecture / graph / message-flow / metrics
python build_report.py                       # builds docs/report.pdf from outputs/results.json
python -m pytest -q tests                    # unit + graph tests
jupyter notebook notebooks/demo.ipynb        # interactive demo
```

`--provider auto` (default) picks Gemini, Groq, Anthropic, OpenAI (`pip install langchain-openai`) in that order by whichever key is set, else offline.
Use `--pause 60` if you still hit free-tier rate limits.

## About the results and the offline mode

The sample interactions, plots, metrics and report in this repository come from a **real LLM run**
(Gemini free tier, see the model name on the report cover and in `outputs/results.json`).

`agent/offline_model.py` is **not a language model**. It is a rule-based stand-in used only by the
unit tests and for drawing the graph, so the graph, state and memory can be tested without an API key.
Do not use it to produce evaluation results.

Observed in the Gemini run: 7/7 queries used the expected tools; 6/7 had no tool error. In Q3 the model
called `create_plot` without a dataset name, the tool defaulted to `'data'` while the model had loaded
the file as `'sales'`, the tool returned an error string, and the model reloaded the file and retried.

## Structure

```
agent/        state.py, tools.py, graph.py, llm.py, offline_model.py
data/         sales.csv (synthetic, seed 42) + generator
notebooks/    demo.ipynb (executed; replays the saved LLM run, optional live cell)
outputs/      results.json, transcripts.md, plots/ (from the Gemini run)
docs/         architecture.png, graph.png, message_flow.png, metrics.png, report.pdf
tests/        test_agent.py
```

## Safety note

`run_python` blocks imports, file access and dunder attributes via a regex and restricted builtins.
This is a teaching-level guard, **not** a security boundary; use a container/subprocess sandbox with
timeouts for untrusted input.
