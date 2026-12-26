"""Groq model initialization for Twiggy Genie."""

from collections.abc import Sequence

from langchain_core.tools import BaseTool
from langchain_groq import ChatGroq

from agent.config import get_agent_settings


def create_chat_model(tools: Sequence[BaseTool]):
    """
    Initialize Groq and bind the supplied LangChain tools.

    The model can request tool calls, but the application
    controls when those tools are actually executed.
    """

    settings = get_agent_settings()

    llm = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        temperature=0,
        reasoning_format="hidden",
        reasoning_effort="low",
        model_kwargs={
            "max_completion_tokens": 768,
        },
        max_retries=2,
        timeout=30,
    )

    llm_with_tools = llm.bind_tools(
        list(tools),
        tool_choice="auto",
    )

    return llm_with_tools