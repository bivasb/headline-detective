# Validation status

## Executed locally

- 21 tests passed, covering request validation, demo extraction, evidence guards, exact matching, ambiguity, unresolved entities, SEC parsing and cache behavior, and mocked model-call limits.
- All Python modules compiled successfully.
- All four generated SVG files parsed successfully.

## Not executed locally

- Two test modules (five integration/graph tests) skipped because the LangGraph and A2A SDK packages were unavailable.
- Dependency installation failed because the execution environment could not resolve PyPI. Streamlit is also unavailable in this environment, so the full app was not launched or visually tested.
- No live OpenAI or SEC requests were made. No paid tokens or cloud resources were consumed.

Run `python -m pip install -e '.[dev]'`, `ruff check .`, `pytest -q -rs`, and `python run_local.py` on a network-enabled machine. The included GitHub Actions workflow will run linting and the complete test suite when pushed to a repository.
