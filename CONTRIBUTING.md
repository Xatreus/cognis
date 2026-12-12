# Contributing

Use a separate worktree and keep test data synthetic. Start with [the Windows setup](README.md#try-it-on-windows) and install `requirements-dev.txt` in the project environment.

1. Reproduce the issue with a focused test. For a catalog change, record its version, expected action, observed evidence, severity, mapping and a changed-behavior regression.
2. Keep provider code separate from assessment execution. Exercise adapter changes through in-memory transports. Test fixtures must work without credentials or live endpoints.
3. Run `python -m ruff check .`, `python -m ruff format --check .` and `python -m pytest -q`. Use a dedicated disposable PostgreSQL instance and a loopback browser for integration tests. See [the test instructions](README.md#test-and-contribute).
4. Update the relevant architecture, release status, changelog and verification record. Distinguish observed outcomes from pending platform checks. Review `git status --short --untracked-files=all` and `git diff --check` before proposing changes.

Never include local secrets, grants, databases, personal data or customer exports. Follow [SECURITY.md](SECURITY.md) for private reports. Contributions are distributed under the [MIT license](LICENSE).
