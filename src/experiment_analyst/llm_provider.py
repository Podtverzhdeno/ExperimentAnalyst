"""LLM provider for creating language model clients.

This module handles creating LLM clients for different providers
(OpenRouter, OpenAI, Anthropic, Ollama) based on configuration.
"""

from typing import Optional

from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI

from experiment_analyst.utils.config import Config, get_config


# ============================================
# LLM Client Factory
# ============================================


class LLMProvider:
    """Factory for creating LLM clients based on configuration."""

    def __init__(self, config: Optional[Config] = None):
        """Initialize LLM provider.

        Args:
            config: Configuration object. If None, loads from get_config().
        """
        self.config = config or get_config()

    def get_llm(self, node_type: str):
        """Get LLM client for a specific node type.

        Args:
            node_type: Type of node ("comparator", "explainer").

        Returns:
            LangChain chat model instance.

        Raises:
            ValueError: If provider is not configured or unsupported.
        """
        # Get provider and model tier
        provider_name = self.config.llm.default_provider
        model_tier = self.config.llm.node_assignments.get(node_type, "full")

        # Get provider config
        if provider_name not in self.config.llm.providers:
            raise ValueError(f"Provider '{provider_name}' not configured")

        provider_config = self.config.llm.providers[provider_name]

        # Get model name
        if model_tier not in provider_config.models:
            raise ValueError(
                f"Model tier '{model_tier}' not configured for provider '{provider_name}'"
            )

        model_name = provider_config.models[model_tier]

        # Create client based on provider
        return self._create_client(provider_name, provider_config, model_name)

    def _create_client(self, provider_name: str, provider_config, model_name: str):
        """Create LLM client for specific provider.

        Args:
            provider_name: Name of provider.
            provider_config: Provider configuration.
            model_name: Model name to use.

        Returns:
            LangChain chat model instance.
        """
        if provider_name == "openrouter":
            return self._create_openrouter_client(provider_config, model_name)
        elif provider_name == "openai":
            return self._create_openai_client(provider_config, model_name)
        elif provider_name == "anthropic":
            return self._create_anthropic_client(provider_config, model_name)
        elif provider_name == "ollama":
            return self._create_ollama_client(provider_config, model_name)
        else:
            raise ValueError(f"Unsupported provider: {provider_name}")

    def _create_openrouter_client(self, config, model_name: str):
        """Create OpenRouter client.

        OpenRouter uses OpenAI-compatible API.
        """
        if not config.api_key:
            raise ValueError("OpenRouter API key not configured")

        return ChatOpenAI(
            model=model_name,
            api_key=config.api_key,
            base_url=config.base_url or "https://openrouter.ai/api/v1",
            temperature=0.7,
        )

    def _create_openai_client(self, config, model_name: str):
        """Create OpenAI client."""
        if not config.api_key:
            raise ValueError("OpenAI API key not configured")

        return ChatOpenAI(
            model=model_name,
            api_key=config.api_key,
            base_url=config.base_url,
            temperature=0.7,
        )

    def _create_anthropic_client(self, config, model_name: str):
        """Create Anthropic (Claude) client."""
        if not config.api_key:
            raise ValueError("Anthropic API key not configured")

        return ChatAnthropic(
            model=model_name,
            api_key=config.api_key,
            temperature=0.7,
        )

    def _create_ollama_client(self, config, model_name: str):
        """Create Ollama client (local models)."""
        return ChatOpenAI(
            model=model_name,
            base_url=config.base_url or "http://localhost:11434/v1",
            api_key="ollama",  # Ollama doesn't need real API key
            temperature=0.7,
        )


# ============================================
# Global Instance
# ============================================

_provider_instance: Optional[LLMProvider] = None


def get_llm_provider() -> LLMProvider:
    """Get global LLM provider instance.

    Returns:
        LLMProvider instance.
    """
    global _provider_instance
    if _provider_instance is None:
        _provider_instance = LLMProvider()
    return _provider_instance


def get_llm(node_type: str):
    """Get LLM client for a specific node type.

    Convenience function that uses the global provider.

    Args:
        node_type: Type of node ("comparator", "explainer").

    Returns:
        LangChain chat model instance.

    Example:
        >>> llm = get_llm("comparator")
        >>> response = llm.invoke("Analyze this data...")
    """
    provider = get_llm_provider()
    return provider.get_llm(node_type)


def reset_llm_provider():
    """Reset global LLM provider instance.

    Useful for testing.
    """
    global _provider_instance
    _provider_instance = None
