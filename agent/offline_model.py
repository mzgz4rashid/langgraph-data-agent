"""Deterministic, rule-based stand-in for an LLM (NO real language model).

It exposes the same interface as a chat model (``bind_tools`` + AIMessage with
``tool_calls``) so the *graph, tools, state and memory* can be tested and demoed
without an API key. It maps a few query patterns to fixed tool-call plans and
writes a templated final answer from the tool outputs. Use a real provider
(``--provider anthropic``) for genuine reasoning.
"""
import uuid
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

CSV = "data/sales.csv"


def _call(tool_name, /, **args):
    return {"name": tool_name, "args": args, "id": f"call_{uuid.uuid4().hex[:8]}", "type": "tool_call"}


def _plan(q: str, loaded: bool):
    q = q.lower()
    load = [] if loaded else [_call("load_csv", path=CSV, name="data")]
    if "overview" in q or "describe" in q:
        return load + [_call("describe_data", name="data")]
    if "highest total revenue" in q or "which region" in q:
        return load + [_call("run_python", code=(
            "t = df.groupby('region')['revenue'].sum().sort_values(ascending=False)\n"
            "print(t.round(0).to_string())\n"
            "print('Top region:', t.index[0], '| share of total: %.1f%%' % (100*t.iloc[0]/t.sum()))"))]
    if "correlation" in q:
        return load + [
            _call("run_python", code=("print('Pearson r (marketing_spend vs revenue): %.3f' % "
                                      "df['marketing_spend'].corr(df['revenue']))")),
            _call("create_plot", kind="scatter", x="marketing_spend", y="revenue",
                  title="Marketing spend vs revenue", filename="scatter_marketing_revenue.png")]
    if "over time" in q or "monthly" in q:
        return load + [_call("create_plot", kind="line", x="date", y="revenue", agg="sum",
                             title="Total monthly revenue", filename="line_monthly_revenue.png")]
    if "average revenue per product" in q or "bar" in q:
        return load + [
            _call("run_python", code=(
                "p = df.pivot_table(index='region', columns='product', values='revenue', aggfunc='mean').round(1)\n"
                "print(p.to_string())\n"
                "s = p.stack(); print('Best combination:', s.idxmax(), round(s.max(), 1))")),
            _call("create_plot", kind="bar", x="region", y="revenue", group_by="product", agg="mean",
                  title="Average revenue per product by region", filename="bar_avg_revenue_region_product.png")]
    if "growth" in q:
        return load + [_call("run_python", code=(
            "m = df.groupby(df['date'].dt.to_period('M'))['revenue'].sum()\n"
            "g = (m.pct_change()*100).round(2).tail(6)\nprint(g.to_string())\n"
            "print('Average MoM growth over last 6 months: %.2f%%' % g.mean())"))]
    if "top 3" in q or "top three" in q:
        return load + [_call("run_python", code=(
            "m = df.groupby(df['date'].dt.strftime('%Y-%m'))['revenue'].sum().sort_values(ascending=False)\n"
            "print(m.head(3).round(0).to_string())"))]
    return load + [_call("describe_data", name="data")]


class OfflinePlannerChatModel(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "offline-rule-based-planner"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last_h = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
        query = messages[last_h].content
        done = [m for m in messages[last_h + 1:] if isinstance(m, ToolMessage)]
        loaded = any(isinstance(m, ToolMessage) and m.name == "load_csv" and "ERROR" not in m.content
                     for m in messages[:last_h])
        plan = _plan(query, loaded)
        if len(done) < len(plan):
            msg = AIMessage(content="", tool_calls=[plan[len(done)]])
        else:
            steps = " -> ".join(m.name for m in done) or "no tools"
            text = [m.content for m in done if not m.content.startswith("Plot saved")
                    and not m.content.startswith("Loaded")]
            plots = [m.content for m in done if m.content.startswith("Plot saved")]
            body = text[-1] if text else ""
            msg = AIMessage(content=f"Tools used: {steps}." + (f"\n\n{body}" if body else "") + ("\n\n" + "\n".join(plots) if plots else ""))
        return ChatResult(generations=[ChatGeneration(message=msg)])
