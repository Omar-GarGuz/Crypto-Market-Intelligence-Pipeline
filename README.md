# Crypto Market Intelligence Pipeline

A comprehensive cryptocurrency price monitoring and intelligence system that collects real-time market data and generates weekly AI summaries, with automated alerts and monitoring.

## Overview

This pipeline continuously monitors cryptocurrency prices from CoinGecko, stores the data in PostgreSQL, generates weekly AI-powered market summaries, and provides real-time monitoring with alerts via Telegram.

### Key Features

- **ETL Pipeline**: Collects crypto data every 15 minutes
- **Weekly AI Summaries**: Generated via Anthropic/Gemini/Groq LLMs
- **Real-time Monitoring**: Checks data freshness every 6 hours
- **Telegram Alerts**: Notifications for stale data and market updates
- **Production Ready**: Comprehensive testing, linting, and CI/CD
- **Self-documented**: Complete beginner-friendly documentation
- **Phase 4 Complete**: Integration tests, backfill script, health check, systemd timers

## Quick Start

```bash
# 1. Setup
make install              # Create virtual environment and install dependencies

# 2. Configure
# Copy the example and edit with your settings
cp .env.example .env
# Fill in DATABASE_URL, LLM API keys, etc.

# 3. Initialize Database
# Run these SQL commands on your PostgreSQL instance
# (via `make psql` or your preferred PostgreSQL client)
cat sql/001_schema.sql
# Then:
cat sql/002_views.sql

# 4. Start Services
make up                 # Start n8n container (monitoring only)

# 5. Test One Collection
make run               # Collect a single snapshot

# 6. Generate Sample Summary
make summarize         # Generate a sample weekly summary

# 7. Optional: Run Health Check
# make health_check     # Verify pipeline health
```

## Architecture Overview

### Components

| Component | Purpose | Location |
|-----------|---------|----------|
| **Python ETL Pipeline** | Collects and stores crypto data | `src/crypto_pipeline/` |
| **n8n** | Monitors data freshness and sends alerts | Docker container |
| **PostgreSQL + Supabase** | Stores all crypto data and summaries | PostgreSQL |
| **CoinGecko API** | Source of cryptocurrency data | External API |
| **LLM Provider** | Generates weekly market summaries | Anthropic/Gemini/Groq |
| **Telegram Bot** | Sends alerts to your phone | n8n workflow |

### Data Flow

1. **Collection (Every 15 minutes)**:
   - Python extracts prices from CoinGecko
   - Transforms raw JSON into database rows
   - Validates data integrity
   - Loads into PostgreSQL

2. **Weekly Summary (Every Monday 08:00)**:
   - Queries last 7 days of price data
   - Computes market metrics (price changes, volumes, etc.)
   - Sends metrics to LLM for analysis
   - Stores AI-generated summary

3. **Monitoring (Every 6 hours)**:
   - n8n checks for stale data (>8 hours)
   - Sends Telegram alert if data is stale
   - Logs all monitoring activity

## Configuration

### Environment Variables

Copy `.env.example` to `.env` and fill in the required values:

```bash
# PostgreSQL Connection (Required)
# Use Supabase Session Pooler for IPv4 compatibility
DATABASE_URL=postgresql+psycopg://postgres.<project-ref>:<password>@aws-1-<region>.pooler.supabase.com:5432/postgres?sslmode=require

# LLM Provider API Key (Required - choose one)
ANTHROPIC_API_KEY=your_anthropic_key_here
# OR
GEMINI_API_KEY=your_gemini_key_here
# OR
GROQ_API_KEY=your_groq_key_here

# Optional Pipeline Configuration
CRYPTO_COIN_IDS=bitcoin,ethereum,solana  # Cryptocurrencies to monitor
CRYPTO_VS_CURRENCIES=usd,cop               # Target currencies
LLM_PROVIDER=anthropic                    # Which LLM to use
LOG_LEVEL=INFO                            # Logging verbosity
LOG_FILE=/var/log/crypto-pipeline.log     # Enable log rotation
```

**Important Notes:**

- **Session Pooler Required**: Use the Session Pooler URL, not direct PostgreSQL connection
- **IPv4 Compatibility**: Free Supabase tier requires Session Pooler for IPv4
- **Secrets Management**: Keep `.env` secure and never commit to version control

## Usage

### Common Commands

| Command | Purpose |
|---------|---------|
| `make install` | Set up virtual environment and install dependencies |
| `make up` | Start n8n container |
| `make down` | Stop n8n container |
| `make ps` | List running containers |
| `make logs` | View n8n container logs |
| `make lint` | Check code style and issues |
| `make format` | Auto-format code |
| `make test` | Run all tests |
| `make run` | Run ETL pipeline (collect mode) |
| `make summarize` | Run weekly summary generation |
| `make psql` | Open PostgreSQL shell with your database |
| `make health_check` | Check pipeline health (optional) |

### Pipeline Commands

#### `make run` - Collect Mode
Collects current cryptocurrency prices and stores them in the database. Safe to run repeatedly - duplicate data is automatically ignored.

#### `make summarize` - Weekly Summary
Generates AI-powered weekly market summary from the last 7 days of data and stores it in the database.

### n8n Workflow

1. **Import Workflow**: Import `n8n/workflows/crypto-data-monitor.json` into n8n UI
2. **Configure Credentials**:
   - PostgreSQL: Use your `DATABASE_URL`
   - Telegram: Add bot token and chat ID
3. **Activate**: Enable the workflow
4. **Schedule**: Runs automatically every 6 hours at :30 minutes past the hour

### n8n Workflow Details

- **Schedule**: Every 6 hours at :30 (e.g., 00:30, 06:30, 12:30, 18:30)
- **Logic**: Checks if the most recent data is older than 8 hours
- **Alert**: Sends formatted Telegram message if data is stale
- **Status**: Logs all monitoring activities

## Technical Details

### Database Schema

#### Tables

**`crypto_market_snapshot`**
- `id`: Auto-increment primary key
- `coin_id`: CoinGecko identifier (e.g., "bitcoin")
- `symbol`: Trading symbol (e.g., "BTC")
- `currency`: Target currency (e.g., "usd")
- `price`: Current price
- `market_cap`: Market capitalization (nullable)
- `volume_24h`: 24-hour trading volume
- `change_24h_pct`: 24-hour price change percentage
- `collected_at`: When data was collected (UTC)

**`crypto_market_summary`**
- `id`: Auto-increment primary key
- `summary_date`: Date of the summary (UTC date)
- `summary_text`: AI-generated weekly summary
- `created_at`: When summary was created (UTC)

#### Views

**`v_crypto_weekly_change`**
- Computes 7-day percentage change per coin/currency
- Used for Power BI dashboards

### ETL Process

#### Collection
1. **Extract**: Calls CoinGecko `/simple/price` endpoint
2. **Transform**: Flattens nested JSON into tabular format
3. **Validate**: Ensures data quality (price > 0, required fields)
4. **Load**: Inserts into PostgreSQL with conflict handling

#### Summarization
1. **Query**: Retrieves last 7 days of snapshot data
2. **Compute**: Calculates weekly metrics using SQL
3. **Prompt**: Builds LLM prompt with metrics only
4. **Generate**: Calls LLM to create summary
5. **Store**: Upserts summary into database

### Monitoring

n8n monitors the system by:
- Querying the latest `collected_at` timestamp
- Checking if data is older than 8 hours
- Sending Telegram alerts for stale data
- Logging all activities for auditing

## Testing

### Test Structure

```bash
make test
```

**Unit Tests (6)**
- `test_transform.py`: Tests data transformation logic
- `test_validate.py`: Tests data validation rules

**Integration Tests (5)**
- `test_integration.py`: Tests pipeline with real PostgreSQL using testcontainers

### Test Coverage

- ✅ Data extraction from CoinGecko
- ✅ JSON transformation logic
- ✅ Data validation (positive prices, required fields)
- ✅ Database operations (insert, upsert, conflict handling)
- ✅ Weekly summary generation
- ✅ LLM integration
- ✅ Error handling

## Development

### Project Structure

```
src/crypto_pipeline/
  ├── config.py           # Configuration management
  ├── extract.py          # CoinGecko API client
  ├── transform.py        # Data transformation
  ├── validate.py         # Data validation
  ├── load.py             # Database operations
  ├── summary.py          # Weekly summary generation
  ├── pipeline.py         # CLI entry point
  └── logging_config.py   # Logging configuration

tests/
  ├── test_transform.py   # Transformation tests
  └── test_validate.py    # Validation tests

n8n/workflows/
  └── crypto-data-monitor.json  # Monitoring workflow


```

### Development Workflow

1. **Code Changes**: Make changes to Python source files
2. **Test**: Run `make test` to ensure everything passes
3. **Lint**: Run `make lint` to check code quality
4. **Format**: Run `make format` to auto-format code
5. **Commit**: Stage and commit changes
6. **Deploy**: Run on production server with systemd timers

### Local Development

#### With Docker

```bash
# Start n8n
make up

# Run pipeline
.venv/bin/python -m crypto_pipeline.pipeline collect
.venv/bin/python -m crypto_pipeline.pipeline summarize
```

#### Without Docker

```bash
# Start PostgreSQL locally (if needed)
# Then run the commands above
```

## Production Deployment

### Systemd Timer Setup

For production deployments, use systemd timers instead of cron:

```bash
# Create unit files as described in docs
# Then:
sudo systemctl daemon-reload
sudo systemctl enable --now crypto-collect.timer crypto-summarize.timer

# Check status
systemctl list-timers | grep crypto
```

### Container Orchestration

For Kubernetes or Docker Swarm deployments, refer to the deployment documentation.

## Evidence / Proof of Operation

Below are screenshots showing the pipeline running end-to-end:

### Dashboard (Weekly Market Summary)
![Crypto Dashboard](assets/screenshotdashboard1.jpg)
*Database snapshots and AI-generated weekly market summaries stored in Supabase/PostgreSQL.*

![Crypto Dashboard — Updated](assets/screenshotdashboard2.jpg)
*Additional dashboard evidence showing updated market data.*

### n8n Monitoring Workflow
![n8n Workflow](assets/screenshotn8n1.jpg)
*Self-hosted n8n container monitoring data freshness and sending Telegram alerts every 6 hours.*

![n8n Workflow — Updated](assets/screenshotn8n2.jpg)
*Additional n8n monitoring evidence showing updated Telegram alerting logic.*

## Troubleshooting

### Common Issues

#### "Database connection fails"
- Verify `DATABASE_URL` in `.env` is correct
- Ensure PostgreSQL is accessible from your network
- Check if Session Pooler is being used (required for IPv4)

#### "Telegram messages not received"
- Verify Telegram bot token and chat ID
- Check n8n logs for Telegram errors
- Ensure bot is added to the correct chat/channel

#### "Pipeline stops unexpectedly"
- Check system logs (`.env` with `LOG_FILE=/var/log/crypto-pipeline.log`)
- Verify cron/systemd timer configuration
- Ensure all dependencies are installed

#### "LLM API key errors"
- Verify the API key in `.env` is valid
- Check if the key has sufficient quota
- Try a different LLM provider if needed

## Community & Support

- **GitHub Issues**: Report bugs and request features
- **Documentation**: This README and `/documentation.html`
- **Contributing**: See contributing guidelines in the repository

## License

This project is part of the crypto-market-intelligence-pipeline repository.

## About

Built with ❤️ for cryptocurrency market monitoring and intelligence.

---

*Generated from the crypto-market-intelligence-pipeline project*
*Last updated: $(date)*
