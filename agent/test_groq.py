"""Test the Groq API connection using LangChain."""

from langchain_groq import ChatGroq

from agent.config import get_agent_settings


def test_groq_connection() -> None:
    """Send a test prompt to the configured Groq model."""

    settings = get_agent_settings()

    print("Initializing Groq model...")

    llm = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        reasoning_format="hidden",
        max_retries=2,
        timeout=30,
    )

    print("Sending test request to Groq...")

    response = llm.invoke(
        "Reply with exactly this text: "
        "Groq connection successful."
    )

    print("\nModel response:")
    print(response.content)

    print("\nModel:", settings.groq_model)
    print("SUCCESS: Groq API connection verified.")


if __name__ == "__main__":
    try:
        test_groq_connection()
    except Exception as exc:
        print("\nFAILED: Groq API connection could not be verified.")
        print("Error:", str(exc))
        raise