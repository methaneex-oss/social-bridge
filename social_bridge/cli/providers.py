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
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "free_models": ["deepseek-chat", "deepseek-reasoner"],
        "description": "Strong coding and reasoning models at low cost.",
    },
    "mistral": {
        "name": "Mistral AI",
        "base_url": "https://api.mistral.ai/v1",
        "default_model": "mistral-tiny",
        "free_models": ["mistral-tiny", "open-mistral-7b"],
        "description": "European models, fast and capable.",
    },
    "cohere": {
        "name": "Cohere",
        "base_url": "https://api.cohere.ai/v1",
        "default_model": "command-light",
        "free_models": ["command-light"],
        "description": "Enterprise-grade language models.",
    },
    "perplexity": {
        "name": "Perplexity",
        "base_url": "https://api.perplexity.ai",
        "default_model": "sonar-small-chat",
        "free_models": ["sonar-small-chat"],
        "description": "Models with live web search built in.",
    },
    "ai21": {
        "name": "AI21 Labs",
        "base_url": "https://api.ai21.com/studio/v1",
        "default_model": "j2-light",
        "free_models": ["j2-light"],
        "description": "Jurassic language models for text generation.",
    },
    "huggingface": {
        "name": "Hugging Face",
        "base_url": "https://api-inference.huggingface.co",
        "default_model": "gpt2",
        "free_models": ["gpt2", "distilbert-base-uncased"],
        "description": "Hosted open models from the Hugging Face Hub.",
    },
    "together": {
        "name": "Together AI",
        "base_url": "https://api.together.xyz/v1",
        "default_model": "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo",
        "free_models": ["meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo"],
        "description": "Fast inference on open models.",
    },
    "xai": {
        "name": "xAI (Grok)",
        "base_url": "https://api.x.ai/v1",
        "default_model": "grok-beta",
        "free_models": ["grok-beta"],
        "description": "Grok models from Elon Musk's xAI.",
    },
    "groq2": {
        "name": "Groq (secondary)",
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "gemma2-9b-it",
        "free_models": ["gemma2-9b-it", "llama-3.1-8b-instant"],
        "description": "Ultra-fast inference on Llama and Gemma.",
    },
    "openrouter2": {
        "name": "OpenRouter (backup)",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "google/gemma-7b-it:free",
        "free_models": ["google/gemma-7b-it:free", "meta-llama/llama-3.1-8b-instruct:free"],
        "description": "Aggregate access to 100+ models.",
    },
    "nvidia": {
        "name": "NVIDIA NIM",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "default_model": "meta/llama-3.1-8b-instruct",
        "free_models": ["meta/llama-3.1-8b-instruct"],
        "description": "NVIDIA-hosted inference microservices.",
    },
    "replicate": {
        "name": "Replicate",
        "base_url": "https://api.replicate.com/v1",
        "default_model": "meta/meta-llama-3.1-8b-instruct",
        "free_models": [],
        "description": "Run open models on demand, pay per use.",
    },
    "anyscale": {
        "name": "Anyscale Endpoints",
        "base_url": "https://api.endpoints.anyscale.com/v1",
        "default_model": "meta-llama/Llama-3.1-8B-Instruct-hf",
        "free_models": [],
        "description": "Serverless endpoints for open models.",
    },
    "cloudflare": {
        "name": "Cloudflare Workers AI",
        "base_url": "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/",
        "default_model": "@cf/meta/llama-3.1-8b-instruct",
        "free_models": ["@cf/meta/llama-3.1-8b-instruct"],
        "description": "Run models on Cloudflare's global network.",
    },
    "aleph-alpha": {
        "name": "Aleph Alpha",
        "base_url": "https://api.aleph-alpha.com",
        "default_model": "luminous-base",
        "free_models": ["luminous-base"],
        "description": "European sovereign AI models.",
    },
    "fireworks": {
        "name": "Fireworks AI",
        "base_url": "https://api.fireworks.ai/inference/v1",
        "default_model": "accounts/fireworks/models/llama-v3-8b-instruct",
        "free_models": ["accounts/fireworks/models/llama-v3-8b-instruct"],
        "description": "Fast inference for open models.",
    },
    "baseten": {
        "name": "Baseten",
        "base_url": "https://api.baseten.co/production/v1",
        "default_model": "meta-llama-3-8b-instruct",
        "free_models": [],
        "description": "Serverless GPU inference for open models.",
    },
    "predibase": {
        "name": "Predibase",
        "base_url": "https://app.predibase.com/v1",
        "default_model": "meta-llama/Meta-Llama-3.1-8B-Instruct",
        "free_models": [],
        "description": "Fine-tuned and open model endpoints.",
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
    from .colors import header, subheader, bullet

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


# ---------- Dynamic model resolution (loads free default when key connected) ----------

def _secrets_dir() -> Path:
    """Get secrets directory."""
    from pathlib import Path
    return Path(__file__).resolve().parent.parent.parent / "secrets"


def _key_file(provider_key: str) -> Path:
    """Get API key file path for a provider."""
    # Map provider keys to secret filenames
    mapping = {
        "openrouter": "openrouter_key.json",
        "groq": "groq_key.json",
        "ollama": "ollama_key.json",
        "openai": "openai_key.json",
        "anthropic": "anthropic_key.json",
        "google": "google_ai_key.json",
        "deepseek": "deepseek_key.json",
        "mistral": "mistral_key.json",
        "cohere": "cohere_key.json",
        "perplexity": "perplexity_key.json",
        "ai21": "ai21_key.json",
        "huggingface": "huggingface_key.json",
        "together": "together_key.json",
        "xai": "xai_key.json",
        "groq2": "groq_key.json",
        "openrouter2": "openrouter_key.json",
        "nvidia": "nvidia_key.json",
        "replicate": "replicate_key.json",
        "anyscale": "anyscale_key.json",
        "cloudflare": "cloudflare_key.json",
        "aleph-alpha": "aleph_alpha_key.json",
        "fireworks": "fireworks_key.json",
        "baseten": "baseten_key.json",
        "predibase": "predibase_key.json",
    }
    return _secrets_dir() / mapping.get(provider_key, f"{provider_key}_key.json")


def has_connected_key(provider_key: str) -> bool:
    """Check if user has configured an API key for this provider."""
    key_file = _key_file(provider_key)
    if not key_file.exists():
        return False
    try:
        import json
        data = json.loads(key_file.read_text(encoding="utf-8"))
        return bool(data.get("api_key") or data.get("key"))
    except Exception:
        return False


def get_free_default_model(provider_key: str) -> str:
    """Get the first free model for a provider (dynamic, not hard-coded fallback)."""
    provider = get_provider(provider_key)
    free = provider.get("free_models", [])
    if free:
        return free[0]
    # Fallback to default_model if no free list
    return provider.get("default_model", "")


def resolve_model_for_provider(provider_key: str, requested_model: str = None) -> tuple[str, str]:
    """
    Resolve which model to use for a provider.
    Returns (model_name, source) where source is "user", "free_default", or "default".
    """
    provider = get_provider(provider_key)

    # User explicitly requested a model
    if requested_model:
        return requested_model, "user"

    # If key is connected, try to use a free model
    if has_connected_key(provider_key):
        free_default = get_free_default_model(provider_key)
        if free_default:
            return free_default, "free_default"

    # Otherwise use the provider's default_model
    return provider.get("default_model", ""), "default"


# ---------- User-friendly error messages ----------

HTTP_ERROR_MESSAGES = {
    400: "The request was invalid. Check your parameters and try again.",
    401: "Authentication failed. Your API key may be missing, expired, or invalid. Please re-run the auth flow.",
    402: "Your account has run out of credits or hit a billing limit. Add credits or check your plan.",
    403: "Access denied. Your key may not have permission for this model or endpoint.",
    404: "The requested model or endpoint was not found. It may have been renamed or removed.",
    429: "Too many requests. The provider is rate-limiting you. Wait a moment and try again.",
    500: "The provider's server had an internal error. This is temporary — try again in a few minutes.",
    502: "Bad gateway. The provider's service is temporarily unreachable. Try again shortly.",
    503: "The provider's service is temporarily unavailable (maintenance or overload). Try again later.",
    504: "The request timed out. The provider took too long to respond. Try again.",
}


def friendly_error(status_code: int, provider_name: str = "the provider", response_body: str = "") -> str:
    """
    Convert an HTTP error into a plain, helpful message for users.
    """
    if status_code in HTTP_ERROR_MESSAGES:
        base = HTTP_ERROR_MESSAGES[status_code]
    else:
        base = f"Unexpected error from {provider_name} (HTTP {status_code})."

    # Add context from response body if helpful
    if response_body:
        body = response_body.lower()
        if "quota" in body or "limit" in body or "credits" in body:
            base += " Your account may be out of quota."
        elif "invalid" in body and "key" in body:
            base += " Your API key appears invalid."
        elif "model" in body and ("not found" in body or "not available" in body):
            base += " The requested model may not be available on your plan."
        elif "rate" in body:
            base += " You are being rate-limited."

    return base


def raise_friendly(status_code: int, provider_name: str = "the provider", response_body: str = "") -> None:
    """Raise a RuntimeError with a plain user message."""
    raise RuntimeError(friendly_error(status_code, provider_name, response_body))
