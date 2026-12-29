# Homelab Telegram Bot

**Python · Telegram Bot API · Model Context Protocol · Docker · GitHub Actions**

[Guia em português](docs/README.pt-BR.md) · [CI and releases](docs/ci-cd.md)

NotApHome lets me run my homelab from a Telegram chat. I can check a
Raspberry Pi's resource usage, restart a container, or verify which build
is running from my phone. The bot accepts commands from one configured
Telegram user and replies in Brazilian Portuguese.

## Architecture

```text
                        Telegram Bot API
                               ↕
                       HTTPS long polling
                               ↕
                  ┌──────────────────────────┐
                  │   Python Telegram bot    │
                  │ Checks Telegram user ID  │
                  └──────────────────────────┘
                               │
             ┌─────────────────┴─────────────────┐
             │                                   │
           HTTPS                           MCP over HTTP
             ↕                                   ↕
┌──────────────────────────┐        ┌──────────────────────────┐
│   Optional AI provider   │        │    Homelab MCP server    │
│     Natural language     │        │       Local tools        │
└──────────────────────────┘        └──────────────────────────┘
                                                 │
                                          Docker · systemd
                                       Deployments · Finance
```

The bot polls Telegram for updates, so it needs no inbound webhook.
It runs in Docker and reaches a separate MCP server over the Linux host
network. The server handles Docker and systemd operations. The bot container
doesn't mount the Docker socket.

Slash commands work without an AI provider. For free-form questions, the
bot sends the question and available tool descriptions to an OpenAI-compatible
API. It executes the requested tools through MCP and sends the results back
to the provider. Those results can include financial data.

## What you can do from chat

| Command | What happens |
| --- | --- |
| `/versao` | Read the image tag, Git revision, CPU architecture, and runtime locally. Query the running Finance API and dashboard tags through MCP. |
| `/status` | Query the host for CPU, temperature, memory, disk usage, uptime, and running containers. |
| `/restart_docker` | Pick a running container from an inline keyboard to restart it. |
| `/deploy_infra` | Test and update the release agent, then restart its systemd user timer. |
| `/finance Nov/26` | Retrieve the financial summary for a specific month. |
| `/options` | List all available commands. |

## Example interaction

```text
/versao

🤖 NotApHome

📦 Versão: v1.2.0
🔖 Commit: 6864509
🏗 Arquitetura: ARM64
🐳 Ambiente: Docker

💰 Finance
API: v1.0.0
Dashboard: v1.0.0
```

This command also helps isolate failures. If `/versao` responds but `/status`
fails, the bot can still receive and answer messages. The MCP connection is
a good place to check next.

## Delivery and health checks

- **Build once.** [CI](.github/workflows/ci.yaml) runs Ruff and unit tests,
  then builds Linux AMD64 and ARM64 images and tests each one offline.
- **Release by PR title.** After a merge from `staging` to `main`, the
  [release workflow](.github/workflows/release.yaml) uses the PR title to
  select a version bump. It tags the tested commit and promotes the same
  multi-platform image by digest on GitHub Container Registry.
- **Verify the running bot.** A separate deployment agent checks for stable
  releases. Docker monitors a [heartbeat](app/health.py) written by the bot's
  event loop while polling is active. The probe runs locally, so an MCP
  outage alone won't mark the bot unhealthy.

## Getting started

For a production deployment, the [release agent](https://github.com/douglasdalves/homelab-deploy)
keeps the Compose file and private environment files in
`~/homelab-deploy/services/telegram-bot/`. The host pulls a versioned image
from GHCR and can run without a checkout of this repository.

### Build from source

You'll need a Telegram bot token, your numeric Telegram user ID, and a
running Homelab MCP server for infrastructure commands. On Linux with Docker
Compose, copy [`.env.example`](.env.example) to `.env`, set
`TELEGRAM_ALLOWED_USER_ID` and `MCP_URL`, and put `TELEGRAM_BOT_TOKEN` in
a separate `.env.token` file. Run one bot instance per token.

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Send `/versao` and `/status` in Telegram to verify the setup. The
[Portuguese guide](docs/README.pt-BR.md) covers configuration, migration
from systemd, optional AI features, and troubleshooting.
