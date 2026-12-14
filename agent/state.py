"""Graph state definition.

The state is a TypedDict with a single key, ``messages``. The ``add_messages``
reducer *appends* new messages (and merges by id) instead of overwriting the
list, which is what gives the agent its conversational memory.
"""
from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
