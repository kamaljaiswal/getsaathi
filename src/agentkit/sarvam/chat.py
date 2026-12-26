"""The models the agents think with, all of Sarvam's Token Factory: one key, one place where the words go."""
from langchain_core.language_models import BaseChatModel
from langchain_sarvam import ChatSarvam

USUAL = "sarvam-105b"


def model(name: str = "") -> BaseChatModel:
    """"sarvam-105b:none" is a model and how hard it thinks first; without the second part, as Sarvam sets it for that model.
    ChatSarvam reads SARVAM_API_KEY itself. The agent decides about trying again, so the SDK does not."""
    name, _, effort = (name or USUAL).partition(":")
    return ChatSarvam(model=name, temperature=0, reasoning_effort=effort or None, model_kwargs={"request_options": {"max_retries": 0}})
