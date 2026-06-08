"""
Selector de provider del modelo (mock o Foundry/DeepSeek).

Conmutador por variable de entorno (siguiendo el enunciado del profesor):
    LLM_PROVIDER=mock       (por defecto, no requiere credenciales)
    LLM_PROVIDER=foundry    (Azure AI Foundry → DeepSeek-V4-Flash)
"""
import os

from .base import Provider
from .mock import MockProvider
from .foundry import FoundryProvider


def get_provider() -> Provider:
    name = os.getenv("LLM_PROVIDER", "mock").strip().lower()
    if name == "foundry":
        return FoundryProvider()
    return MockProvider()
