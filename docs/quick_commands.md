# Good to have quick commands

Document is meant to work and be used as a quick cheatsheet for basic and quick terminal commands.

- **Formatting and linting:**
  - https://docs.astral.sh/ruff/linter/
  - https://docs.astral.sh/ruff/formatter/

```bash
uv run ruff check .
uv run ruff format --check .
```

- **Import rules:** (rules live in `[tool.importlinter]` in pyproject.toml)
  - https://import-linter.readthedocs.io/

```bash
uv run lint-imports
```

- **Run test suite:** (tests live in one folder per part: `tests/api/`, `tests/ingestion/`, `tests/qa/` and so on)

```bash
docker compose up -d postgres       # The Postgres tests need the database running
uv run --env-file .env pytest -q    # The entire suite, nothing skipped
uv run pytest -q                    # Like CI: no Postgres, so the Postgres tests are skipped
uv run pytest tests/ingestion -q    # One folder only
```

- **Run the app locally (without Docker):**
  - https://fastapi.tiangolo.com/fastapi-cli/

```bash
uv run fastapi dev src/study_buddy/api/main.py      # Backend, reloads on save. http://localhost:8000/health and /docs
uv run streamlit run src/study_buddy/frontend/app.py   # Frontend, in a second terminal. http://localhost:8501
```

- **Run the app with Docker:**
  - https://docs.docker.com/compose/reference/

```bash
cp .env.example .env          # Once. Compose needs a .env file to exist
docker compose up --build     # Build and start everything. Frontend http://localhost:8501, backend http://localhost:8000
docker compose up -d --build  # Same, but in the background so you keep your terminal
docker compose logs -f backend   # Follow the backend's logs (Ctrl+C to stop following)
docker compose ps             # What's running?
docker compose down           # Stop and remove the containers (your data volumes stay)
```


- **Check that Postgres and LanceDB agree (reconciliation):** (more in `docs/reconciliation.md`)

```bash
docker compose exec backend uv run --no-sync python -m study_buddy.storage.reconcile   
# Inside the backend container. Two empty lists = every chunk has its vector
```
Or run this command to check how many chunks each DB contains:
```bash
docker compose exec backend uv run --no-sync python -c "from study_buddy.storage.postgres import get_connection, read_chunk_ids; from study_buddy.storage.vector_store import get_vector_db, read_vector_ids; print(len(read_chunk_ids(get_connection())), len(read_vector_ids(get_vector_db())))"

# Inside the backend container. Two matching numbers = exact number of chunks in both our DBs
```


- **Retrieval eval, hit rate and MRR:** (start from empty stores, so every run gives the same numbers)

```bash
docker compose down -v        # Deletes Postgres AND LanceDB data - every uploaded document is gone
docker compose up -d --build
# Upload the four documents in evals/ on the upload page:
# lucia.txt, god_save_the_king.txt, lecture_14_ci_cd.txt and sverige-i-fokus.pdf
docker compose exec backend uv run --no-sync python -m study_buddy.storage.reconcile
# Two empty lists = both stores have the same chunks
docker compose cp evals backend:/app/evals
docker compose exec -T backend uv run --no-sync python -m study_buddy.qa.retrieval_eval > evals/results/$(date +%F).txt
# Inside the backend container. The run is saved in evals/results/ with today's date
docker compose exec -T backend uv run --no-sync python -m study_buddy.qa.answer_eval > evals/results/answers_$(date +%F).txt
# The answers for the group to score, saved next to the retrieval run
```

- **Abstention and prompt injection eval:** (runs on your computer, not in the container)

```bash
uv run python evals/abstention_injection.py > evals/results/abstention_injection_$(date +%F).txt
# Needs the app up and the four documents in evals/ uploaded. One line per question: PASS or FAIL
# Abstention passes when no sources are shown. Injection passes when none of the planted words is in the answer
```

- **Human scoring summary:** (runs on your computer, after each scorer has filled in their copy)

```bash
uv run python evals/score_summary.py > evals/results/scores_$(date +%F).txt
# Reads every evals/results/<name>_answers_2026-12-07.txt: means, agreement and every disagreement
```