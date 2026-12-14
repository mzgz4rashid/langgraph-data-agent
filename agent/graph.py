"""LangGraph workflow: START -> llm -> (tools -> llm)* -> END."""
from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, START
from langgraph.prebuilt import ToolNode, tools_condition

from .state import AgentState
from .tools import TOOLS

SYSTEM_PROMPT = (
    "You are a careful data-science assistant. You can load CSV files, profile them, "
    "run pandas code and create charts using the provided tools. Always load the data "
    "before analysing it, prefer tools over guessing numbers, use several tools in "
    "sequence when a question needs it, and finish with a short plain-language answer "
    "that cites the numbers returned by the tools."
)


def build_graph(llm, checkpointer=None):
    """Compile the agent graph for any chat model that supports ``bind_tools``."""
    llm_with_tools = llm.bind_tools(TOOLS)

    def llm_node(state: AgentState):
        reply = llm_with_tools.invoke([SystemMessage(content=SYSTEM_PROMPT)] + state["messages"])
        return {"messages": [reply]}

    builder = StateGraph(AgentState)
    builder.add_node("llm", llm_node)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_edge(START, "llm")
    builder.add_conditional_edges("llm", tools_condition)  # -> "tools" or END
    builder.add_edge("tools", "llm")
    return builder.compile(checkpointer=checkpointer)
