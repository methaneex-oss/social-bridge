"""AI Provider presets — preset base URLs, models, and provider names.

Users only pick a provider and enter their API key. No stress, no manual URLs.
"""

from typing import Dict, List

PROVIDERS: Dict[str, Dict] = {
    "openrouter": {
        "name": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "meta-llama/llama-3.1-8b-instruct:free",
        "free_models": [
            "meta-llama/llama-3.1-8b-instruct:free",
            "google/gemma-7b-it:free",
            "microsoft/wizardlm-2-8x22b:free",
            "nousresearch/nous-capybara-7b:free",
            "huggingfaceh4/zephyr-7b-beta:free",
        ],
        "description": "100+ models, many completely free. Best starting point.",
    },
    "groq": {
        "name": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.1-8b-instant",
        "free_models": [
            "llama-3.1-8b-instant",
            "llama-3.1-70b-versatile",
            "gemma2-9b-it",
        ],
        "description": "Ultra-fast inference, generous free tier.",
    },
    "ollama": {
        "name": "Ollama (Local)",
        "base_url": "http://localhost:11434/v1",
        "default_model": "llama3.1:8b",
        "free_models": [
            "llama3.1:8b",
            "llama3.2:3b",
            "phi3:mini",
            "gemma2:2b",
        ],
        "description": "Runs locally on your machine. Completely free, no API key needed.",
        "api_key_optional": True,
    },
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-3.5-turbo",
        "free_models": ["gpt-3.5-turbo", "gpt-4o-mini"],
        "description": "Original GPT models. Paid after free trial credits.",
    },
    "anthropic": {
        "name": "Anthropic (Claude)",
        "base_url": "https://api.anthropic.com",
        "default_model": "claude-3-haiku-20240307",
        "free_models": ["claude-3-haiku-20240307"],
        "description": "Claude models. Pay-per-use, cheapest model is Haiku.",
    },
    "google": {
        "name": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "default_model": "gemini-1.5-flash-latest",
        "free_models": ["gemini-1.5-flash-latest", "gemini-1.5-pro-latest"],
        "description": "Google's models with generous free daily limits.",
    },
}


def list_providers() -> List[str]:
    """Return sorted provider keys."""
    return sorted(PROVIDERS.keys())


def get_provider(key: str) -> Dict:
    """Get provider config by key, or raise KeyError."""
    if key not in PROVIDERS:
        raise KeyError(f"Unknown provider: {key}. Available: {', '.join(list_providers())}")
    return PROVIDERS[key]


def is_free_model(provider_key: str, model: str) -> bool:
    """Check if a model is in the free list for a provider."""
    provider = get_provider(provider_key)
    return model in provider.get("free_models", []) or model == provider.get("default_model", "")


def needs_api_key(provider_key: str) -> bool:
    """Check if provider requires an API key."""
    provider = get_provider(provider_key)
    return not provider.get("api_key_optional", False)


def render_provider_table() -> None:
    """Print a formatted table of all providers."""
    from .colors import header, subheader, bullet, info, warning

    print(f"\n{header('🤖 Available AI Providers')}")
    print(f"{'─' * 70}")
    for key, p in PROVIDERS.items():
        key_needs = "" if needs_api_key(key) else " (no key needed)"
        print(f"\n  {subheader(p['name'])}{key_needs}")
        print(f"    {bullet('Base URL: ' + p['base_url'])}")
        print(f"    {bullet('Default model: ' + p['default_model'])}")
        free_models = p.get("free_models", [])
        fm_str = ", ".join(free_models[:3])
        fm_suffix = "... " if len(free_models) > 3 else ""
        print(f"    {bullet('Free models: ' + fm_str + fm_suffix)}")
        print(f"    {bullet(p['description'])}")
    print()
