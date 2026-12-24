"""The model the agents think with."""
from langchain_core.language_models import BaseChatModel
from langchain_sarvam import ChatSarvam


def model() -> BaseChatModel:
    """Sarvam 105B. ChatSarvam reads SARVAM_API_KEY itself. The agent decides about trying again, so the SDK does not."""
    return ChatSarvam(model="sarvam-105b", temperature=0, model_kwargs={"request_options": {"max_retries": 0}})
