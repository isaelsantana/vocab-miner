from providers import PROVIDERS, get_provider, resolve_model, build_endpoint


def test_registry_defaults_match_previous_hardcoded_values():
    assert PROVIDERS["claude"].default_model == "claude-sonnet-4-20250514"
    assert PROVIDERS["openai"].default_model == "gpt-4o-mini"
    assert PROVIDERS["gemini"].default_model == "gemini-1.5-flash"
    assert all(p.max_tokens == 600 and p.timeout == 30 for p in PROVIDERS.values())
    assert PROVIDERS["claude"].api_version == "2023-06-01"


def test_default_model_is_listed_in_models():
    for p in PROVIDERS.values():
        assert p.default_model in [m.id for m in p.models]


def test_resolve_model_empty_none_and_whitespace_use_default():
    for v in ("", None, "   "):
        assert resolve_model("openai", v) == "gpt-4o-mini"


def test_resolve_model_keeps_custom_value_stripped():
    assert resolve_model("claude", " my-custom-model ") == "my-custom-model"


def test_get_provider_unknown_falls_back_to_openai():
    assert get_provider("nope").key == "openai"


def test_build_endpoint_quotes_model():
    url = build_endpoint(PROVIDERS["gemini"], "a/b?c")
    assert "a%2Fb%3Fc" in url and "/a/b" not in url
