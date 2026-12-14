"""LLM factory: Gemini (free tier), Groq (free tier), Anthropic, OpenAI, or the offline planner."""
import os


def get_llm(provider: str = "auto", model: str | None = None):
    if provider == "auto":
        for env, name in [("GOOGLE_API_KEY", "gemini"), ("GROQ_API_KEY", "groq"),
                          ("ANTHROPIC_API_KEY", "anthropic"), ("OPENAI_API_KEY", "openai")]:
            if os.getenv(env):
                provider = name
                break
        else:
            provider = "offline"
    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
                                      temperature=0), "gemini"
    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
                        temperature=0), "groq"
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
                             temperature=0, max_tokens=1500), "anthropic"
    if provider == "openai":
        from langchain_openai import ChatOpenAI  # pip install langchain-openai
        return ChatOpenAI(model=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0), "openai"
    from .offline_model import OfflinePlannerChatModel
    return OfflinePlannerChatModel(), "offline"
