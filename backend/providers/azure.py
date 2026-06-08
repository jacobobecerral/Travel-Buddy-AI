# DEPRECATED: este módulo se conservó de la versión sesión 1.
# En sesión 2 el proveedor es Azure AI Foundry → DeepSeek-V4-Flash.
# Ver `foundry.py`.
from .foundry import FoundryProvider as _AzureOpenAIProvider  # noqa: F401  (alias retrocompatible)
