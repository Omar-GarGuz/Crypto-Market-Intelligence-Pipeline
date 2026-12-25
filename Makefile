.PHONY: install up down ps logs lint format test run summarize psql

#Crete the virtual environment and install dependencies
install:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements.txt

#
#Start the n8n container in detached mode
up:
	docker compose up -d

#Shuts down the n8n container and removes it
down:
	docker compose down

#Show the status of the n8n container
ps:
	docker compose ps

#Follow the logs of the n8n container
logs:
	docker compose logs -f n8n

#Checks the code for linting issues using ruff
lint:
	.venv/bin/ruff check src tests

#Formats the code using ruff
format:
	.venv/bin/ruff format src tests

#Runs the tests using pytest
test:
	.venv/bin/pytest -v

#Runs the data collection pipeline
run:
	PYTHONPATH=src .venv/bin/python -m crypto_pipeline.pipeline collect

#Generates a summary of the collected data
summarize:
	PYTHONPATH=src .venv/bin/python -m crypto_pipeline.pipeline summarize

#Opens a psql shell connected to the database specified in the .env file
psql:
	@bash -c 'set -a; source .env; set +a; \
	psql "$$(echo $$DATABASE_URL | sed "s/+psycopg//")"'

#Runs the health check script
health_check:
	.venv/bin/python scripts/health_check.py 2>/dev/null || python scripts/health_check.py 2>/dev/null || python3 scripts/health_check.py 2>/dev/null || echo "No health_check.py found, see scripts/ directory"
