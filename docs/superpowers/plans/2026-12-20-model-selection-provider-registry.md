# Model Selection and Provider Registry Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the user pick the AI model per provider in Settings, and move every hardcoded API detail (endpoints, API version, max tokens, timeout, model list, defaults) into one developer-only registry file.

**Architecture:** A new `providers.py` holds a static registry (`PROVIDERS`) that is NOT exposed in `config.json`/Settings; updating a model list or endpoint is a one-file edit. `config.json` stores only the user's choice per provider (`<provider>_model`, empty string = "use the registry default"). `AIWorker` and the Settings tab read from the registry, so the three per-provider blocks in the UI collapse into one loop.

**Tech Stack:** Python 3.11, PyQt via `aqt.qt`, `urllib.request`, pytest.

**Spec:** the request text (no separate spec file): "let the user choose which model to use, like a combo/checkbox in settings, and make it easy to update; also the API details are hardcoded, make them configurable but not for the end user."

## Global Constraints

- Anki min version 23.10; tests must run with the fake `aqt` from `tests/conftest.py` (no real Qt).
- No new third-party dependencies; HTTP stays raw `urllib.request`.
- `AIWorker.__init__` positional order stays `(word, provider, api_key, mode, current_sentence)`; new `model` is a trailing keyword arg, default `""`.
- Existing behavior is preserved when no model is configured: defaults are the currently hardcoded `claude-sonnet-4-20250514`, `gpt-4o-mini`, `gemini-1.5-flash`; `max_tokens` 600; timeout 30; Claude `anthropic-version` `2023-06-01`.
- Provider dispatch rule stays: anything not `claude`/`gemini` falls through to OpenAI.
- `config.example.json` must stay in sync with `get_config()` defaults; `vocab_miner.zip` must contain `providers.py` and never real keys.
- `vocab_miner.py` must import the registry with a fallback: `from . import providers` inside Anki, `import providers` under pytest (top-level import).

## Review Focus

- Existing user `config.json` without any `*_model` keys: behaves exactly as before (registry default).
- Model value that is empty or whitespace-only: treated as "default", never sent to the API as `""`.
- Custom model ID typed by the user (not in the registry list): saved and sent as typed, and still shown after reopening Settings.
- Gemini model ID is interpolated into the URL path: must be URL-quoted so odd input cannot alter the path.
- Unknown provider string in config: falls back to OpenAI settings without raising `KeyError`.

---

### Task 1: Provider registry (`providers.py`)

**Files:**
- Create: `providers.py`
- Test: `tests/test_providers.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class ModelOption: id: str; label: str`
  - `@dataclass(frozen=True) class ProviderSpec: key: str; label: str; endpoint: str; models: tuple[ModelOption, ...]; default_model: str; key_url: str; key_placeholder: str; max_tokens: int = 600; timeout: int = 30; api_version: str = ""` — `endpoint` may contain `{model}`.
  - `PROVIDERS: dict[str, ProviderSpec]` with keys `"claude"`, `"openai"`, `"gemini"` (insertion order = UI order).
  - `get_provider(key: str) -> ProviderSpec` — unknown key returns `PROVIDERS["openai"]`.
  - `resolve_model(provider: str, configured: str | None) -> str` — stripped `configured` if non-empty, else the provider's `default_model`.
  - `build_endpoint(spec: ProviderSpec, model: str) -> str` — formats `{model}` with `urllib.parse.quote(model, safe="")`.

- [ ] **Step 1: Write the failing tests** in `tests/test_providers.py`

```python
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
```

- [ ] **Step 2: Run** `python -m pytest tests/test_providers.py -v` — Expected: FAIL (`ModuleNotFoundError: providers`).

- [ ] **Step 3: Implement `providers.py`** per the Interfaces block. Endpoints: Claude `https://api.anthropic.com/v1/messages`; OpenAI `https://api.openai.com/v1/chat/completions`; Gemini `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`. `key_url`/`key_placeholder` copied from the current Settings tab (console.anthropic.com/settings/keys + `sk-ant-...`, platform.openai.com/api-keys + `sk-...`, aistudio.google.com/app/apikey + `AIza...`). `models`: the three defaults plus current models for each vendor (verify IDs against vendor docs when implementing). Top-of-file comment: "Developer-only. To add/update a model, edit `models`; to change a default, edit `default_model`."

- [ ] **Step 4: Run** `python -m pytest tests/test_providers.py -v` — Expected: all PASS.

- [ ] **Step 5: Commit** — `git add providers.py tests/test_providers.py && git commit -m "feat: add developer-only provider registry"`

---

### Task 2: `AIWorker` reads from the registry

**Files:**
- Modify: `vocab_miner.py:45-141` (`AIWorker.__init__`, `_call_claude`, `_call_gemini`, `_call_openai`), imports at top
- Test: `tests/test_vocab_miner.py` (extend `TestCallClaude`, `TestCallGemini`, `TestCallOpenAI`)

**Interfaces:**
- Consumes: `get_provider`, `resolve_model`, `build_endpoint` from Task 1.
- Produces: `AIWorker.__init__(self, word, provider, api_key, mode="full", current_sentence="", model="")`; `self.model` is the resolved model ID (via `resolve_model(provider, model)`).

- [ ] **Step 1: Write failing tests** (reuse `_fake_response` / `patch("urllib.request.urlopen")` as in existing tests; read the sent body via `mock_url.call_args[0][0]`)

```python
def test_claude_default_model_sent():          # no model arg
    assert body["model"] == "claude-sonnet-4-20250514"
def test_claude_custom_model_sent():           # AIWorker(..., model="claude-x")
    assert body["model"] == "claude-x"
def test_openai_custom_model_sent():
    assert body["model"] == "gpt-x"
def test_gemini_model_in_url():                # model="gemini-x"
    assert "/models/gemini-x:generateContent" in req.full_url
def test_gemini_model_is_url_quoted():         # model="a/b"
    assert "/models/a%2Fb:generateContent" in req.full_url
def test_empty_model_uses_default():           # model="  " for openai
    assert body["model"] == "gpt-4o-mini"
```

Extend `_make_worker` with a trailing `model=""` parameter.

- [ ] **Step 2: Run** `python -m pytest tests/test_vocab_miner.py -v` — Expected: new tests FAIL, old ones PASS.

- [ ] **Step 3: Modify `vocab_miner.py`**: add the import with fallback (`try: from . import providers as _prov / except ImportError: import providers as _prov`); store `self.spec = get_provider(provider)` and `self.model` in `__init__`; replace the literal model, URL, `anthropic-version`, `max_tokens` and `timeout` in the three `_call_*` methods with `self.spec` / `self.model` values (Gemini URL via `build_endpoint` plus `?key=`). `_call_ai` dispatch is unchanged.

- [ ] **Step 4: Run** `python -m pytest tests/ -v` — Expected: all PASS (existing routing and `max_tokens == 600` tests included).

- [ ] **Step 5: Commit** — `git add vocab_miner.py tests/test_vocab_miner.py && git commit -m "refactor: AIWorker takes model, endpoint and limits from provider registry"`

---

### Task 3: Config + Settings UI model selector

**Files:**
- Modify: `vocab_miner.py` — `get_config` (:24-37), `_build_settings_tab` (:324-406), `_load_settings`, `_save_settings`, `_get_active_key`, the two `provider_label` dicts in `_generate`/`_on_error`, and both `AIWorker(...)` construction sites (`_generate`, `_regenerate_sentence`)
- Modify: `config.example.json`, `build.sh`, `CLAUDE.md`
- Test: `tests/test_vocab_miner.py` (new `TestConfig`)

**Interfaces:**
- Consumes: `PROVIDERS`, `resolve_model` (Task 1); `AIWorker(..., model=...)` (Task 2).
- Produces:
  - `get_config()` gains `"claude_model"`, `"openai_model"`, `"gemini_model"`, each default `""`.
  - `VocabMinerDialog._get_active_model(self) -> str` returns the raw selected/typed model for the active provider (`""` = default).
  - Settings widgets: `self.cfg_keys: dict[str, QLineEdit]` and `self.cfg_models: dict[str, QComboBox]` keyed by provider key.

- [ ] **Step 1: Write failing tests**

```python
class TestConfig(unittest.TestCase):
    def test_model_keys_default_to_empty_string(self):
        mw.addonManager.getConfig.return_value = {}     # mw from vocab_miner module
        cfg = get_config()
        assert (cfg["claude_model"], cfg["openai_model"], cfg["gemini_model"]) == ("", "", "")
    def test_saved_model_is_returned(self):
        mw.addonManager.getConfig.return_value = {"openai_model": "gpt-x"}
        assert get_config()["openai_model"] == "gpt-x"
    def test_legacy_config_without_model_keys_still_loads(self):
        mw.addonManager.getConfig.return_value = {"provider": "claude", "claude_key": "k"}
        assert get_config()["claude_model"] == ""
```

- [ ] **Step 2: Run** `python -m pytest tests/test_vocab_miner.py::TestConfig -v` — Expected: FAIL (`KeyError: 'claude_model'`).

- [ ] **Step 3: Implement `get_config` and `config.example.json`** — add the three `*_model` keys with `""`; keep the example in sync.

- [ ] **Step 4: Run** the `TestConfig` tests — Expected: PASS.

- [ ] **Step 5: Refactor the Settings tab** (not unit-testable under the fake Qt; verified manually in Step 7). Replace the three copy-pasted key groups with one loop over `PROVIDERS`: per provider a group titled `f"{spec.label} API Key"` containing the key field (placeholder `spec.key_placeholder`, link `spec.key_url`) and an **editable** `QComboBox` "Model:" whose first item is `"Default (<default_model>)"` with data `""` followed by `spec.models` (data = model id). `_load_settings` selects by `findData`; if the stored value is non-empty and not found, `setEditText` it so a custom ID survives. `_save_settings` stores `currentData()` when the typed text equals a list entry's label, else the stripped typed text (`""` when blank or equal to the default entry). `_get_active_key` and the status/error `provider_label` use `PROVIDERS[...]`/`cfg_keys`; pass `model=self._get_active_model()` to both `AIWorker(...)` calls. The provider-selection combo is populated from `PROVIDERS`.

- [ ] **Step 6: Packaging and docs** — `build.sh`: copy `providers.py` and add it to the `zip` command. `CLAUDE.md`: Architecture section lists `providers.py` and the "adding a provider" checklist becomes "add a `ProviderSpec` to `PROVIDERS`, a `_call_<provider>` in `AIWorker`, a `_call_ai` branch, config keys, `config.example.json`".

- [ ] **Step 7: Verify** — run `python -m pytest tests/ -v` (all PASS), then `./build.sh && unzip -l vocab_miner.zip` (must list `providers.py`; `unzip -p vocab_miner.zip config.json` must show empty keys and models). Manual: copy files into Anki's `addons21/vocab_miner/`, restart, confirm each provider shows a model dropdown, choose a model, save, reopen, generate a card; type a custom ID, save, reopen, confirm it persists; delete the `*_model` keys from `config.json` and confirm generation still works.

- [ ] **Step 8: Commit** — `git add vocab_miner.py config.example.json build.sh CLAUDE.md tests/test_vocab_miner.py && git commit -m "feat: per-provider model selection in settings"`. Do not regenerate or commit `vocab_miner.zip` here; that is a separate release commit per CLAUDE.md.

---

## Self-review notes

- Coverage: model choice in Settings (Task 3), easy to update (registry `models`/`default_model`, Task 1), hardcoded API details moved and not user-facing (Tasks 1–2, absent from `config.json`).
- Decision: the per-session cache key stays `(word, provider)`; switching model for the same word returns the cached result until the dialog is reopened. Add the model to the key only if you want that changed.
- Decision: empty string means "use registry default", so bumping `default_model` in a release also upgrades users who never chose a model.
