[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)

# Google Forms AI Agent

Type *"a signup form for my weekend soccer league, with a photo upload"* and get back a real, working Google Form in your Drive. That's the whole idea.

![Screenshot of the Google Forms AI Agent application](docs/home-1.png)

## How it works

You sign in with Google and describe the form you want. A remote [MCP server](https://modelcontextprotocol.io) turns your description into a form structure, and the app creates it in your Drive using your own credentials. No AI runs on your machine — you just need a free demo token (step 4 below).

> **Note:** This is a community project, not an official Google product.

## Run it locally

You'll need **Python 3.12+**, **[uv](https://docs.astral.sh/uv/)**, and **OpenSSL**.

### 1. Clone and install

```bash
git clone https://github.com/ndamulelonemakh/google-forms-agent.git
cd google-forms-agent
make setup
```

`make setup` installs dependencies and generates a self-signed HTTPS certificate. (Google OAuth requires HTTPS, even on localhost.)

### 2. Set up Google OAuth

The app creates forms in *your* Drive, so it needs an OAuth client from your own Google Cloud project:

1. In [Google Cloud Console](https://console.cloud.google.com/apis/credentials), enable the **Google Forms**, **Google Drive**, and **Google People** APIs.
2. Under **Credentials**, create an OAuth client ID of type **Web application**.
3. Add `https://localhost:5000/callback` as an authorized redirect URI.
4. Download the client JSON and save it as `.google/credentials.json` (this path is gitignored).

### 3. Configure

```bash
cp env.example .env
```

Open `.env` and fill in the three required values:

```dotenv
AUTH_SECRET=                # generate with: openssl rand -base64 32
GOOGLE_CREDENTIALS_FILE=.google/credentials.json
AUTH_CALLBACK_URL=https://localhost:5000/callback
```

Everything else in [env.example](env.example) is optional and explained in the file itself.

### 4. Grab an MCP token

Go to the [demo token page](https://google-forms-mcp-688596250797.europe-west1.run.app/client/request-test-token), enter your email, and copy the token into `.env` as `MCP_AUTH_SECRET`.

Tokens last 24 hours, one per email per day. When yours expires, grab a new one the same way. Your email is only used for rate limiting — you won't receive any mail.

### 5. Run

```bash
make dev
```

Open <https://localhost:5000> (your browser will warn about the self-signed certificate — that's expected, click through), sign in with Google, and try a prompt like:

> A registration form for my pre-school, for children aged 3–5 in London. Include student details, two guardian contacts, a proof-of-payment upload for the deposit, and a terms and conditions agreement.

That's it. ✨

## Docker

```bash
docker build -t google-forms-agent .

docker run --rm -p 5000:5000 \
  -v "$(pwd)/.google/credentials.json:/app/.google/credentials.json:ro" \
  -e AUTH_SECRET="$(openssl rand -base64 32)" \
  -e GOOGLE_CREDENTIALS_FILE="/app/.google/credentials.json" \
  -e AUTH_CALLBACK_URL="https://localhost:5000/callback" \
  -e MCP_SERVER_URL="https://google-forms-mcp-688596250797.europe-west1.run.app/mcp" \
  -e MCP_AUTH_SECRET="<your-demo-token>" \
  google-forms-agent
```

Deploying somewhere real? Set `AUTH_CALLBACK_URL` to your public URL plus `/callback`, register that URL on your OAuth client, and read the [deployment guide](docs/DEPLOYMENT.md) — it covers Render, Railway, Fly.io, and plain VPS setups step by step.

## Development

```bash
make dev       # run locally on https://localhost:5000
make test      # run tests (external calls are mocked, no credentials needed)
make lint      # ruff check
make format    # ruff autofix
```

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) to get started and [ROADMAP.md](ROADMAP.md) for ideas worth picking up.

> **Keep secrets out of git:** `.env`, `.google/`, `.ssl/`, OAuth client JSONs, Firebase service accounts, and MCP tokens must never be committed. And since prompts are processed by the remote MCP server, don't send anything confidential.

## Troubleshooting

### "OAuth 2 MUST utilize https"

Google refuses plain-HTTP callbacks. Generate a self-signed certificate (or just run `make setup`, which does this for you):

```bash
openssl req -x509 -newkey rsa:4096 -keyout key.pem -out cert.pem -days 365 -nodes -subj '/CN=localhost'
```

### File upload questions fail with "folderId: Field required"

Forms with file upload questions need a Drive folder to store the uploads. Create a folder in your Google Drive, copy its ID from the URL (the part after `/folders/`), and add it to `.env`:

```dotenv
DEFAULT_UPLOAD_FOLDER_ID=1a2b3c4d5e...
```

Then restart the app. The Google account you sign in with must have write access to that folder.

## License

[GNU Affero General Public License v3.0](LICENSE)
