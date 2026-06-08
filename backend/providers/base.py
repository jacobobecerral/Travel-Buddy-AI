"""Interfaz común de los providers del modelo."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


class ProviderError(RuntimeError):
    """Fallo invocando al provider."""


class ProviderTimeout(ProviderError):
    """El provider no respondió a tiempo."""


@dataclass
class ProviderResult:
    """Resultado homogéneo devuelto por cualquier provider."""
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    deployment: Optional[str] = None


class Provider(ABC):
    name: str = "base"

    @abstractmethod
    def generate(self, user_input: str, *, temperature: float, max_tokens: int) -> ProviderResult:
        raise NotImplementedError
