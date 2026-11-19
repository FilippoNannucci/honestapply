"""The generative model, wrapped for Pydantic AI. The one place to change provider, model or thinking."""
import pydantic_ai
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.providers.openai import OpenAIProvider

from . import config

pydantic_ai.BANNER_ENABLED = False  # no Logfire advert at start-up: our own trace is the terminal output


def chat_model() -> OpenAIChatModel:
    """Local Ollama by default; any OpenAI-compatible service (Groq, Gemini) if LLM_BASE_URL says so."""
    if "localhost" in config.LLM_BASE_URL or "127.0.0.1" in config.LLM_BASE_URL:
        provider = OllamaProvider(base_url=config.LLM_BASE_URL)
    else:
        provider = OpenAIProvider(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)
    return OpenAIChatModel(config.LLM_MODEL, provider=provider)


def settings_for(step: str) -> OpenAIChatModelSettings:
    """Thinking on or off for one step. 'none' turns it off (writing /no_think in the prompt does not work)."""
    if config.THINKING.get(step, False):
        return OpenAIChatModelSettings()
    return OpenAIChatModelSettings(openai_reasoning_effort="none")
