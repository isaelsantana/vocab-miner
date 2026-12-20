"""Provider registry. Developer-only: NOT exposed in config.json or Settings.

To add/update a model, edit `models`; to change a default, edit `default_model`.
An empty user choice (`<provider>_model` == "") resolves to `default_model`.
"""
from dataclasses import dataclass
from urllib.parse import quote


@dataclass(frozen=True)
class ModelOption:
    id: str
    label: str


@dataclass(frozen=True)
class ProviderSpec:
    key: str
    label: str
    endpoint: str  # may contain "{model}"
    models: tuple
    default_model: str
    key_url: str
    key_placeholder: str
    max_tokens: int = 600
    timeout: int = 30
    api_version: str = ""


PROVIDERS = {
    "claude": ProviderSpec(
        key="claude",
        label="Claude (Anthropic)",
        endpoint="https://api.anthropic.com/v1/messages",
        models=(
            ModelOption("claude-sonnet-4-20250514", "Claude Sonnet 4"),
            ModelOption("claude-haiku-5-5", "Claude Haiku 5.5"),
            ModelOption("claude-sonnet-5-5", "Claude Sonnet 5.5"),
            ModelOption("claude-opus-5-5", "Claude Opus 5.5"),
        ),
        default_model="claude-sonnet-4-20250514",
        key_url="https://console.anthropic.com/settings/keys",
        key_placeholder="sk-ant-...",
        api_version="2023-06-01",
    ),
    "openai": ProviderSpec(
        key="openai",
        label="ChatGPT (OpenAI)",
        endpoint="https://api.openai.com/v1/chat/completions",
        models=(
            ModelOption("gpt-4o-mini", "GPT-4o mini"),
            ModelOption("gpt-4o", "GPT-4o"),
            ModelOption("gpt-4.1-mini", "GPT-4.1 mini"),
            ModelOption("gpt-4.1", "GPT-4.1"),
        ),
        default_model="gpt-4o-mini",
        key_url="https://platform.openai.com/api-keys",
        key_placeholder="sk-...",
    ),
    "gemini": ProviderSpec(
        key="gemini",
        label="Gemini (Google)",
        endpoint="https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        models=(
            ModelOption("gemini-1.5-flash", "Gemini 1.5 Flash"),
            ModelOption("gemini-2.0-flash", "Gemini 2.0 Flash"),
            ModelOption("gemini-2.5-flash", "Gemini 2.5 Flash"),
            ModelOption("gemini-2.5-pro", "Gemini 2.5 Pro"),
        ),
        default_model="gemini-1.5-flash",
        key_url="https://aistudio.google.com/app/apikey",
        key_placeholder="AIza...",
    ),
}


def get_provider(key: str) -> ProviderSpec:
    return PROVIDERS.get(key, PROVIDERS["openai"])


def resolve_model(provider: str, configured) -> str:
    value = (configured or "").strip()
    return value or get_provider(provider).default_model


def build_endpoint(spec: ProviderSpec, model: str) -> str:
    return spec.endpoint.format(model=quote(model, safe=""))
