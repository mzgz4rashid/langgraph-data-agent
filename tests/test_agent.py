import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver

from agent import build_graph
from agent.llm import get_llm
from agent.tools import load_csv, describe_data, run_python, create_plot, DATASETS


def setup_module():
    DATASETS.clear()
    assert "Loaded" in load_csv.invoke({"path": "data/sales.csv"})


def test_load_missing_file():
    assert load_csv.invoke({"path": "nope.csv"}).startswith("ERROR")


def test_describe():
    assert "288 rows" in describe_data.invoke({"name": "data"})


def test_run_python_ok_and_blocked():
    assert "288" in run_python.invoke({"code": "print(len(df))"})
    assert run_python.invoke({"code": "import os"}).startswith("ERROR: blocked")
    assert run_python.invoke({"code": "print(open('x'))"}).startswith("ERROR: blocked")
    assert run_python.invoke({"code": "print(1/0)"}).startswith("ERROR: ZeroDivisionError")


def test_plot_creates_file():
    r = create_plot.invoke({"kind": "bar", "x": "region", "y": "revenue", "filename": "test_bar.png"})
    assert "Plot saved" in r
    assert (Path(__file__).resolve().parent.parent / "outputs/plots/test_bar.png").exists()
    (Path(__file__).resolve().parent.parent / "outputs/plots/test_bar.png").unlink()


def test_plot_bad_column():
    assert create_plot.invoke({"kind": "line", "x": "zzz", "y": "revenue"}).startswith("ERROR")


def test_graph_multi_step_and_memory():
    DATASETS.clear()
    llm, _ = get_llm("offline")
    g = build_graph(llm, MemorySaver())
    cfg = {"configurable": {"thread_id": "t"}}
    out = g.invoke({"messages": [HumanMessage("Compute the correlation between marketing_spend and revenue "
                                              "and show a scatter plot.")]}, cfg)
    names = [m.name for m in out["messages"] if m.type == "tool"]
    assert names == ["load_csv", "run_python", "create_plot"]
    out2 = g.invoke({"messages": [HumanMessage("Now show the top 3 months by revenue.")]}, cfg)
    names2 = [m.name for m in out2["messages"] if m.type == "tool"][len(names):]
    assert names2 == ["run_python"]  # no reload: state/memory carried over
