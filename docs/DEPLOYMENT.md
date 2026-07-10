# Deployment Guide

This guide describes how to deploy the Google Forms Agent web application to various cloud platforms or a self-managed Linux VPS.

By default, the application connects to a hosted generation service, meaning you only need to host the Flask web application. Deployment options covered in this guide include:

1. [Render Hosting](#1-render-hosting) (SaaS, supports secret file mounts)
2. [Railway Deployment](#2-railway-hosting) (PaaS, container/nixpacks-based, supports base64 config)
3. [Fly.io Deployment](#3-flyio-hosting) (Micro-VM platform, supports secrets)
4. [Linux VPS Deployment](#4-vps-hosting-ubuntu-debian) (Virtual Private Server with Systemd, Gunicorn, and Nginx)

---

## Environment Variables Reference

Set these variables on your hosting provider or in your server environment:

| Variable | Required? | Description |
| --- | --- | --- |
| `AUTH_SECRET` | **Yes** | Flask session signing secret. Generate a unique key using `openssl rand -base64 32`. |
| `GOOGLE_CREDENTIALS_FILE` | *Conditional* | Local path to the OAuth client credentials JSON file. (e.g. `/app/.google/credentials.json`). Required if not using `GOOGLE_CREDENTIALS_JSON_BASE64`. |
| `GOOGLE_CREDENTIALS_JSON_BASE64` | *Conditional* | Base64-encoded string *or* raw JSON string of your Google web client credentials. Recommended for Fly.io, Railway, and other platforms without native secret file mounts. |
| `AUTH_CALLBACK_URL` | **Yes**| Public URL of your deployed application plus `/callback` (e.g., `https://yourdomain.com/callback`). This **must** be registered in your Google Cloud Console. |
| `DEFAULT_UPLOAD_FOLDER_ID` | No | Fallback Google Drive folder ID for file upload fields created on the forms. |
| `FIREBASE_CREDENTIALS_PATH` | No | Path to Firebase key JSON if using Firestore database persistence. |
| `FIREBASE_CREDENTIALS_JSON_BASE64` | No | Base64-encoded string *or* raw JSON string of the Firebase service account JSON. |
| `FIRESTORE_DATABASE_NAME` | No | Firestore database ID. Defaults to `(default)`. |
| `MCP_SERVER_URL` | **Yes** | Generation service URL. Use the hosted default from `env.example`. |
| `MCP_AUTH_SECRET` | **Yes** | Demo JWT for the generation service. Obtain one at <https://google-forms-mcp-688596250797.europe-west1.run.app/client/request-test-token>. Tokens expire every 24 hours; automate refresh if running long-lived deployments. |

---

## 1. Render Hosting

Render is a fully managed cloud platform that supports both environment variables and **Secret Files**, making Google Credentials JSON deployment exceptionally simple.

### Steps to Deploy on Render

1. Create a new **Web Service** on Render and connect it to your GitHub/GitLab repository.
2. In the configuration settings, set:
   - **Environment**: `Python` or `Docker` (using our included `Dockerfile`)
   - **Build Command**: `pip install uv && uv sync --no-dev` (if using python environment)
   - **Start Command**: `gunicorn app.server:app` (or `gunicorn -w 4 -b 0.0.0.0:$PORT app.server:app`)
3. Go to the **Environment** tab of your Render service:
   - Add a **Secret File**:
     - **Filename**: `credentials.json`
     - **Content**: Paste the entire contents of your Google OAuth client credentials JSON under this file.
     - Note down the mount path Render provides (typically `/etc/secrets/credentials.json` or `/opt/render/project/src/credentials.json`).
4. Add the following **Environment Variables**:
   - `AUTH_SECRET`: Run `openssl rand -base64 32` locally and use the output.
   - `GOOGLE_CREDENTIALS_FILE`: Mount path of your Render secret file (e.g., `/etc/secrets/credentials.json`).
   - `AUTH_CALLBACK_URL`: `https://YOUR-APP-NAME.onrender.com/callback` (adjust to match your Render subdomain).
5. In the **Google Cloud Console** under APIs & Services > Credentials:
   - Add `https://YOUR-APP-NAME.onrender.com/callback` to the **Authorized redirect URIs** of your OAuth 2.0 Client ID.
6. Deploy the service. Once built, open your application URL and verify the login/authorization flow.

---

## 2. Railway Hosting

Railway is a modern PaaS platform that uses Nixpacks to auto-configure build and runtime environments. Because Railway does not support mounting multi-line secret files on basic tiers out-of-the-box, we use the `GOOGLE_CREDENTIALS_JSON_BASE64` environment variable option.

### Steps to Deploy on Railway

1. Install the Railway CLI or connect your GitHub repository directly from the [Railway Dashboard](https://railway.app).
2. Create a new service from your repository.
3. In the Railway dashboard, navigate to **Variables** and add:
   - `AUTH_SECRET`: (generated production secret keys)
   - `GOOGLE_CREDENTIALS_JSON_BASE64`: Paste the raw content of your Google OAuth JSON client credential *or* encode it to base64 first to avoid parsing problems:
     ```bash
     # To encode your JSON file to base64 locally on Linux/macOS:
     cat .google/credentials.json | base64 | tr -d '\n'
     ```
   - `AUTH_CALLBACK_URL`: `https://your-railway-app-domain/callback`
4. Railway will automatically detect the Python project and build it.
5. Setup the start command. Create a lightweight `Procfile` in your repository root (already supported in Railway Nixpacks):
   ```text
   web: gunicorn app.server:app
   ```
   Or set the **Start Command** setting in the Railway dashboard:
   ```bash
   gunicorn --bind 0.0.0.0:$PORT app.server:app
   ```
6. In **Google Cloud Console**, add your custom Railway subdomain (or custom domain) followed by `/callback` to your authorized redirect URIs.

---

## 3. Fly.io Hosting

Fly.io runs applications inside lightweight Firecracker micro-VMs in regions close to your users. It automatically reads a `fly.toml` configuration and integrates seamlessly with Docker and secrets.

### Steps to Deploy on Fly.io

1. Install the flyctl CLI tool: [Fly.io CLI installation](https://fly.io/docs/hands-on/install-cli/).
2. Run `fly launch` in your local project root:
   - It will scan your project, detect the Dockerfile, and generate a `fly.toml` file.
   - Choose a unique app name, geographic region, and complete the configuration steps (disable Postgres or Redis options since this app is stateless/Firestore-based).
3. Set your production secrets securely using `fly secrets set`:
   ```bash
   fly secrets set AUTH_SECRET="$(openssl rand -base64 32)"
   fly secrets set AUTH_CALLBACK_URL="https://your-fly-app-name.fly.dev/callback"
   
   # Encode credentials to base64 and set as a secret:
   fly secrets set GOOGLE_CREDENTIALS_JSON_BASE64="$(cat .google/credentials.json | base64 | tr -d '\n')"
   ```
4. Verify your `fly.toml` configuration. It should expose port `5000` (which is standard for our Docker setup) or override your container's port to `8080`.
   An example standard `fly.toml` internal port routing look like:
   ```toml
   [[services]]
     http_service.internal_port = 5000
     http_service.force_https = true
   ```
5. Deploy your application:
   ```bash
   fly deploy
   ```
6. Don't forget to register your `https://your-fly-app-name.fly.dev/callback` in the Google Cloud Credentials Console.

---

## 4. VPS Hosting (Ubuntu / Debian)

If you are hosting on your own Linux Virtual Private Server (VPS), you can manage the application manually with Systemd, Gunicorn, and Nginx. This setup offers maximal control and handles SSL termination correctly.

### Prerequisites

- A remote Linux box (Ubuntu 22.04+ or Debian 11+ recommended).
- A domain name pointing to your VPS IP address (Google OAuth requires `https://` callback URLs, which Nginx + Let's Encrypt will handle).

### Set Up Steps

#### Step 4.1: Clone and Install
1. Connect to your VPS via SSH and update packages:
   ```bash
   sudo apt update && sudo apt upgrade -y
   sudo apt install git python3-pip python3-venv nginx -y
   ```
2. Clone the repository and navigate into it:
   ```bash
   git clone https://github.com/yourusername/google-forms-agent.git /var/www/google-forms-agent
   cd /var/www/google-forms-agent
   ```
3. Install dependencies within a virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install uv
   uv sync --no-dev
   ```

#### Step 4.2: Add Configuration File
Create a production `.env` configuration file inside `/var/www/google-forms-agent/.env`:

```ini
FLASK_ENV=production
AUTH_SECRET=YOUR_GENERATED_SECURE_SECRET
GOOGLE_CREDENTIALS_FILE=/var/www/google-forms-agent/.google/credentials.json
AUTH_CALLBACK_URL=https://yourdomain.com/callback
```
*(Make sure to copy your Google credentials file to `/var/www/google-forms-agent/.google/credentials.json` with appropriate permissions).*

#### Step 4.3: Setup Systemd Service
Create a Systemd service file so Gunicorn runs in the background and restarts automatically on crash.

```bash
sudo nano /etc/systemd/system/google-forms-agent.service
```

Paste the following configuration:

```ini
[Unit]
Description=Google Forms Agent Flask Application
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/google-forms-agent
Environment="PATH=/var/www/google-forms-agent/.venv/bin"
ExecStart=/var/www/google-forms-agent/.venv/bin/gunicorn --workers 3 --bind 127.0.0.1:5000 app.server:app

[Install]
WantedBy=multi-user.target
```

Configure directory permissions:
```bash
sudo chown -R www-data:www-data /var/www/google-forms-agent
```

Enable and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl start google-forms-agent
sudo systemctl enable google-forms-agent
```

Check status:
```bash
sudo systemctl status google-forms-agent
```

#### Step 4.4: Setup Nginx and SSL Certificate
Create an Nginx virtual host configuration:

```bash
sudo nano /etc/nginx/sites-available/google-forms-agent
```

Paste the following Nginx server config block:

```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable the site configuration and restart Nginx:
```bash
sudo ln -s /etc/nginx/sites-available/google-forms-agent /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx
```

Secure the app using Certbot (Let's Encrypt):
```bash
sudo apt install certbot python3-certbot-nginx -y
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
```
*(Select the option to redirect all traffic automatically to HTTPS when prompted by Certbot)*.

Verify system processes are working flawlessly. You now have a solid production deployment!
