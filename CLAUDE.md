# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

An Anki add-on (Python, PyQt via `aqt`) that takes an English word, asks an LLM (Claude, OpenAI or Gemini) for IPA / definition / example sentence / synonyms / breakdown, generates TTS audio with gTTS, and adds the card to a configured deck. It only runs inside Anki (min 23.10); there is no standalone entry point.

## Commands

```bash
python -m pytest tests/ -v                                   # run all tests (CI uses Python 3.11, only pytest installed)
python -m pytest tests/test_vocab_miner.py::TestCache -v     # one class
python -m pytest tests/test_vocab_miner.py -k test_lru_evicts_oldest_entry   # one test
./build.sh                                                   # regenerate vocab_miner.zip for distribution
```

There is no linter or formatter configured. Manual testing means copying the files into Anki's `addons21/vocab_miner/` folder and restarting Anki.

## Architecture

- [__init__.py](__init__.py) is the Anki entry point: it registers a "Vocab Miner" action under the Tools menu that opens `VocabMinerDialog`.
- [providers.py](providers.py) is the developer-only provider registry (`PROVIDERS`): endpoint, API version, max tokens, timeout, model list and default model per provider. It is not exposed in `config.json`; users only store `<provider>_model` (empty string = registry default). To update models, edit this file.
- [vocab_miner.py](vocab_miner.py) holds everything else, in one file:
  - `get_config` / `save_config` wrap `mw.addonManager`. Defaults live in `get_config()`, and [config.example.json](config.example.json) must stay in sync with them (it is what ships in the zip).
  - `AIWorker(QThread)` runs the HTTP call off the UI thread (raw `urllib.request`, no SDKs) and reports through `result` / `error` signals. `mode="full"` generates everything; any other mode only produces a new sentence plus breakdown. Providers are dispatched in `_call_ai`; anything that is not `claude` or `gemini` falls through to OpenAI. Both generators ask the model for JSON only, strip markdown fences, extract the outermost `{...}`, and on a parse failure retry once with a correction prompt before raising.
  - `VocabMinerDialog(QDialog)` is a two-tab UI (miner and settings). It keeps a per-session LRU cache keyed by `(word.lower(), provider)`, builds the Front/Back HTML (target word as `<b><u>`, `[sound:...]` tag on Front), checks for duplicates in the deck, and writes the note through `mw.col`.
  - TTS: `_ensure_gtts` pip-installs `gtts` at runtime into a `vendor/` folder next to the plugin and prepends it to `sys.path`. Audio is saved to Anki's media folder as `vocabminer_<word>.mp3`. Preview playback uses macOS `afplay`.
- Adding a provider means: a `ProviderSpec` in `providers.py`, a `_call_<provider>` and a branch in `AIWorker._call_ai`, `<provider>_key`/`<provider>_model` in `get_config`, and `config.example.json`. The settings tab and labels are generated from `PROVIDERS`.

## Testing

[tests/conftest.py](tests/conftest.py) injects fake `aqt`, `aqt.utils` and `aqt.qt` modules (with stand-in `QThread` and `pyqtSignal`) before `vocab_miner` is imported, so tests run without Anki or Qt. Anything new that needs a Qt or `mw` API must work with that mock. [tests/pytest.ini](tests/pytest.ini) sets `pythonpath = ..`, so run pytest from the repo root.

## Release / packaging

- `vocab_miner.zip` is committed. `build.sh` packs only `vocab_miner.py`, `providers.py`, `__init__.py`, `manifest.json`, and `config.example.json` (renamed to `config.json`), so the zip never contains API keys. Regenerate and commit it for each release (commit history uses "chore: regenerate vocab_miner.zip for vX.Y.Z").
- To release: merge to `main`, then `./release.sh X.Y.Z` (tests, rebuild zip, commit, tag `vX.Y.Z`) and `git push origin main vX.Y.Z`. The tag push triggers [release.yml](.github/workflows/release.yml), which publishes a GitHub Release with the zip attached.
- The local `config.json` is gitignored because it holds API keys. Never commit it, and never use it as the source for the zip.
- CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs the tests on every push and on PRs to `main`. The default branch is `main`.
