# Contributing to Google Forms AI Agent

Thanks for helping improve Google Forms AI Agent. This project is a Flask app that creates Google Forms from natural language prompts using Google OAuth and a hosted generation service.

## Code of Conduct

Be respectful, constructive, inclusive, and focused on the work. If you see behavior that makes the project less welcoming, open an issue or contact the maintainers.

## Development Setup

### Prerequisites

| Requirement | Version | Purpose |
| --- | --- | --- |
| Python | 3.12+ | Runtime |
| uv | Latest | Dependency management |
| Git | Latest | Version control |
| Google Cloud project | N/A | OAuth and Google APIs |

Enable these APIs in your Google Cloud project:

- Google Forms API
- Google Drive API
- Google People API

### Local Setup

```bash
git clone https://github.com/ndamulelonemakh/google-forms-agent.git
cd google-forms-agent
make setup
```

Create a Google OAuth web client and add this redirect URI:

```text
https://localhost:5000/callback
```

Download the OAuth client JSON file and save it somewhere ignored by git, for example `.google/credentials.json`.

Create your local environment:

```bash
cp env.example .env
```

Set the required values:

```bash
AUTH_SECRET=<random-string-from-openssl-rand-base64-32>
GOOGLE_CREDENTIALS_FILE=.google/credentials.json
AUTH_CALLBACK_URL=https://localhost:5000/callback
```

Start the app:

```bash
make dev
```

The app runs at https://localhost:5000.

## Optional Firestore

Firestore is not required for local development. Leave `FIREBASE_CREDENTIALS_PATH` blank to disable persistence. With Firestore disabled, the app still creates Google Forms, but it skips duplicate-title checks, metadata storage, and generation history.

To test Firestore-backed behavior, create a Firebase service account JSON file, keep it out of git, and set:

```bash
FIREBASE_CREDENTIALS_PATH=.google/firebase_credentials.json
FIRESTORE_DATABASE_NAME=(default)
```

## Hosted Generation Service

This app calls a hosted generation service on Cloud Run. Contributors do not need to run any AI infrastructure locally — request a short-lived demo JWT from <https://google-forms-mcp-688596250797.europe-west1.run.app/client/request-test-token> and set it as `MCP_AUTH_SECRET` in your `.env`. `MCP_SERVER_URL` in `env.example` already points at the hosted service. Do not commit MCP secrets.

## Tests and Linters

Run checks before opening a pull request:

```bash
PYTHONPATH=. uv run pytest app/tests/
uv run ruff check app/
```

Useful Make targets:

```bash
make test
make lint
make format
```

## Branches and Commits

Use descriptive branches:

```bash
git checkout -b feature/your-feature-name
git checkout -b fix/issue-description
git checkout -b docs/update-readme
```

Use Conventional Commits:

```text
feat: add form template picker
fix: handle expired OAuth session
docs: clarify local setup
test: add service tests for optional Firestore
```

## Pull Request Checklist

- Tests pass with `PYTHONPATH=. uv run pytest app/tests/`
- Linting passes with `uv run ruff check app/`
- Public behavior is documented when it changes
- No secrets or credential files are committed
- New code follows the existing Flask, Pydantic, and Loguru patterns

## Secrets Policy

Never commit:

- `.env`
- `.google/`
- `.ssl/`
- OAuth client secrets
- Firebase service account files
- MCP auth secrets
- API keys or private keys

If a secret is committed or shared publicly, rotate it immediately. Removing it from the repository is not enough.

## Getting Help

- Read [README.md](README.md)
- Search existing GitHub issues
- Open a new issue with your OS, Python version, reproduction steps, and relevant logs

## License

By contributing, you agree that your contributions are licensed under the [GNU Affero General Public License v3.0](LICENSE).
