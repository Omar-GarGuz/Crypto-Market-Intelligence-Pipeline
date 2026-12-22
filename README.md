# Crypto Market Intelligence Pipeline

Automated ETL + LLM summary for crypto prices (CoinGecko → PostgreSQL → Weekly AI summary).

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  CoinGecko  │────▶│  Python ETL  │────▶│ PostgreSQL  │
│   (free)    │     │  (host cron) │     │ (Supabase)  │
└─────────────┘     └──────────────┘     └──────┬──────┘
                          │                      │
                          ▼                      ▼
                   ┌──────────────┐     ┌─────────────┐
                   │   LLM Summ.  │     │    n8n      │
                   │  (Anthropic/ │     │  (Docker)   │
                   │  Gemini/Groq)│     │  Monitor    │
                   └──────────────┘     └──────┬──────┘
                                               │
                                               ▼
                                        ┌─────────────┐
                                        │  Telegram   │
                                        │   Alert     │
                                        └─────────────┘
```

- **Python pipeline** runs on host via cron (`make run` every 15 min, `make summarize` weekly).
- **n8n** runs in Docker — only monitors DB freshness, alerts if >8h stale.
- **Database**: Supabase PostgreSQL (Session Pooler for IPv4 compatibility).

## Quick Start

```bash
# 1. Clone & install
git clone <repo>
cd crypto-market-intelligence-pipeline
make install

# 2. Configure environment
cp .env.example .env
# Edit .env with your values (see Configuration below)

# 3. Start n8n (monitoring)
make up

# 4. Initialize database
make psql
# In psql:
\i sql/001_schema.sql
\i sql/002_views.sql

# 5. Import n8n workflow
# Open n8n at http://localhost:5678 → Import → n8n/workflows/crypto-data-monitor.json
# Configure Postgres & Telegram credentials in n8n UI

# 6. Test pipeline
make run          # collects one snapshot
make summarize    # generates weekly summary (needs 7 days of data)
```

## Configuration (`.env`)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DATABASE_URL` | **Yes** | — | Supabase **Session Pooler** URL (not direct). Format: `postgresql+psycopg://postgres.<ref>:<pw>@aws-1-<region>.pooler.supabase.com:5432/postgres?sslmode=require` |
| `ANTHROPIC_API_KEY` | Yes* | — | For LLM summaries (or use Gemini/Groq) |
| `GEMINI_API_KEY` | Yes* | — | Alternative LLM provider |
| `GROQ_API_KEY` | Yes* | — | Alternative LLM provider |
| `LLM_PROVIDER` | No | `anthropic` | One of: `anthropic`, `gemini`, `groq` |
| `COINGECKO_API_KEY` | No | — | Optional: higher rate limits |
| `CRYPTO_COIN_IDS` | No | `bitcoin,ethereum,solana` | Comma-separated CoinGecko IDs |
| `CRYPTO_VS_CURRENCIES` | No | `usd,cop` | Comma-separated vs currencies |
| `N8N_PORT` | No | `5678` | n8n web UI port |
| `N8N_ENCRYPTION_KEY` | **Yes** | — | `openssl rand -hex 32` |
| `TZ` | No | `America/Bogota` | Timezone for logs/scheduler |
| `LOG_LEVEL` | No | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |

*At least one LLM API key required for `make summarize`.

### Supabase Session Pooler (Important)
Use **Session Pooler** (port 5432), not Transaction Pooler (port 6543) and not direct connection. The direct connection is IPv6-only on free tier; Session Pooler works over IPv4.

Get it from: Supabase Dashboard → Connect → "Session pooler" tab.
Username is `postgres.<your-project-ref>`, not `postgres`.

## Commands

```bash
make install       # create .venv, install deps
make up            # start n8n container
make down          # stop n8n
make logs          # follow n8n logs
make lint          # ruff check
make format        # ruff format
make test          # pytest
make run           # collect prices → DB
make summarize     # generate weekly LLM summary
make psql          # open psql to the DB
```

## Production Deployment (Cron)

On the host (not in Docker), add to crontab:

```bash
# Collect every 15 minutes
*/15 * * * * cd /path/to/repo && .venv/bin/python -m crypto_pipeline.pipeline collect >> /var/log/crypto-collect.log 2>&1

# Weekly summary every Monday 08:00
0 8 * * 1 cd /path/to/repo && .venv/bin/python -m crypto_pipeline.pipeline summarize >> /var/log/crypto-summarize.log 2>&1
```

Or use systemd timers (see `docs/systemd/` if added).

## Database Schema

- `crypto_market_snapshot` — raw price points, unique on `(coin_id, currency, collected_at)`
- `crypto_market_summary` — weekly LLM summaries, unique on `summary_date`
- `v_crypto_weekly_change` — view for Power BI (7d % change per coin/currency)

## n8n Monitoring Workflow

- Runs every 6h at :30
- Queries `MAX(collected_at)` from snapshots
- If >8h stale → sends Telegram alert
- Import `n8n/workflows/crypto-data-monitor.json` in n8n UI
- Configure credentials:
  - **Postgres**: Host `aws-1-<region>.pooler.supabase.com`, Port `5432`, DB `postgres`, User `postgres.<ref>`, SSL `require`
  - **Telegram**: Bot token + chat ID

## Testing

```bash
make test
```

- `tests/test_transform.py` — JSON→DataFrame logic
- `tests/test_validate.py` — Pandera schema validation

## Project Structure

```
src/crypto_pipeline/
  config.py        # Settings from .env
  extract.py       # CoinGecko API
  transform.py     # JSON → DataFrame
  validate.py      # Pandera schema
  load.py          # SQLAlchemy upserts
  summary.py       # Weekly metrics + LLM
  pipeline.py      # CLI: collect | summarize
  logging_config.py
tests/
sql/
  001_schema.sql
  002_views.sql
n8n/workflows/
  crypto-data-monitor.json
```

## License

MIT