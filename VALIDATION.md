# Validation status

## Executed on GitHub Actions

- Lint passed and all 26 tests passed with no skips, including LangGraph conditional routing and the SDK-to-SDK A2A streaming exchanges.
- The tests use ASGI transports and mocked providers. No live OpenAI or SEC calls were needed.
- [Passing run](https://github.com/bivasb/headline-detective/actions/runs/51708559766), source commit `e06f4dba43035cadc3baf761c707269d6c5f0255`.
- All four README SVG images loaded successfully on GitHub.
- Four SDK deprecation warnings refer to the A2A 0.3 compatibility client. The dependency is bounded below 0.4; upgrading that transport requires migration to ClientFactory.

## Executed locally

- 21 tests passed, covering request validation, demo extraction, evidence guards, exact matching, ambiguity, unresolved entities, SEC parsing and cache behavior, and mocked model-call limits.
- All Python modules compiled successfully.
- All four generated SVG files parsed successfully.

## Not executed locally

- Two test modules (five integration/graph tests) skipped because the LangGraph and A2A SDK packages were unavailable.
- Dependency installation failed because the execution environment could not resolve PyPI. Streamlit is also unavailable in this environment, so the full app was not launched or visually tested.
- No live OpenAI or SEC requests were made. No paid tokens or cloud resources were consumed.

Run `python -m pip install -e '.[dev]'`, `ruff check .`, `pytest -q -rs`, and `python run_local.py` on a network-enabled machine. The GitHub Actions workflow runs linting and the complete test suite on pushes and pull requests. The Streamlit front end still needs a full interactive browser run with the services started; live credentials and AgentCore deployment remain untested.
