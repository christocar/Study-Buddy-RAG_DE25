# Study Buddy

Upload your own study material and ask questions about it. Every answer shows the exact document and passage it is based on, so you can check it yourself instead of taking the AI's word for it.

A source-agnostic RAG app built by four students in the AIOps course, DE25 at STI.

| Upload your material                            | Ask, and see the sources                                                  |
| ----------------------------------------------- | ------------------------------------------------------------------------- |
| ![The upload page](docs/images/upload_page.png) | ![The chat page with the sources dropdown open](docs/images/ask_page.png) |

## Features

- **Upload** `.txt`, `.md` and `.pdf` files, or paste a **YouTube link** to use the transcript.
- **Ask** in your own words. The answer is based only on your material.
- **See the sources** under every answer: the file, the page or second, and the text itself.
- **Says when it doesn't know.** If your material doesn't cover the question, it tells you instead of guessing.

## Architecture

```mermaid
flowchart LR
    subgraph Upload
        F[File or YouTube link] --> L[Loader] --> C[Chunker] --> E1[Embedding<br/>bge-m3]
    end
    subgraph Ask
        Q[Question] --> E2[Embedding<br/>bge-m3] --> S[Vector search] --> R[Read chunks] --> G[Agent<br/>Claude Haiku]
    end
    E1 --> PG[(Postgres<br/>documents, chunks)]
    PG -- chunk ids --> LDB[(LanceDB<br/>vectors)]
    S <--> LDB
    R <--> PG
    G --> A[Answer + sources]
```

- **Two containers and a database.** Streamlit only talks to FastAPI over HTTP, and only the backend touches the databases.
- **Postgres is the source of truth.** It holds the text and where it came from. LanceDB holds only a vector per chunk, under the same `chunk_id`, so it can always be rebuilt from Postgres.
- **One embedding model for both sides.** Questions and chunks go through the same function and model, otherwise their vectors can't be compared.

## Quick start

You need [Docker](https://docs.docker.com/get-docker/) and two API keys (see below).

1. Clone the repo:

   ```bash
   git clone https://github.com/christocar/Study-Buddy-RAG_DE25.git
   cd Study-Buddy-RAG_DE25
   ```

2. Create your `.env` and fill in the keys:

   ```bash
   cp .env.example .env
   ```

3. Start Postgres, the backend and the frontend:

   ```bash
   docker compose up -d --build
   ```

4. Open the app at <http://localhost:8501>. The API docs are at <http://localhost:8000/docs>.

5. Stop it with `docker compose down`. Your documents stay in the volumes. `docker compose down -v` deletes them too.

## Deploy to Azure

Terraform in `terraform/` builds everything from one laptop, and GitHub Actions (`.github/workflows/cd.yml`) deploys new images on merge to main.

| Part     | Runs as                                                  |
| -------- | -------------------------------------------------------- |
| Frontend | Web App (App Service B1)                                 |
| Backend  | Container App, with LanceDB inside the container         |
| Postgres | Azure Database for PostgreSQL, flexible server           |
| Images   | Azure Container Registry, pulled with a managed identity |

To deploy, with Docker running and `az login` done:

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # fill in your keys, never commit it
terraform init
terraform apply
```

The first time, create the tables once with `sql/schema.sql` against the new database.

Good to know:

- **YouTube is blocked from Azure.** YouTube refuses transcript requests from cloud IP addresses, so `POST /youtube` fails in the deploy. It works locally with docker compose. In Azure, use the fallback: copy the transcript from YouTube ("Show transcript"), save it as a `.txt` file and upload it.
- **LanceDB is emptied when the backend restarts, Postgres is not.** After a restart or a new deploy, empty the `chunks` and `documents` tables before uploading again, or the duplicate check returns the old document without vectors.
- **The whole API is behind `API_KEY`** (except `/health`), since the backend address is public.
- **Remove everything after use** with `terraform destroy`. The Web App and the database are billed per hour while they exist.

Step by step, including creating and emptying the tables: [docs/deploy_to_azure.md](docs/deploy_to_azure.md).

## Keys in `.env`

| Name                                                | Needed              | What it is for                                                               |
| --------------------------------------------------- | ------------------- | ---------------------------------------------------------------------------- |
| `ANTHROPIC_API_KEY`                                 | Yes                 | Claude, which writes the answers                                             |
| `GRUNDEN_API_KEY`                                   | Yes                 | The embedding model, `bge-m3` at Grunden.ai                                  |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Yes                 | The database compose creates. Pick your own values                           |
| `POSTGRES_HOST`, `POSTGRES_PORT`                    | Only outside Docker | `localhost` and the port on your machine, for running code and tests locally |
| `LLM_MODEL`                                         | Preset              | Which model answers, as `provider:model`                                     |
| `LANCEDB_PATH`                                      | Preset              | The folder for the vectors when running locally. Compose sets its own        |
| `NVIDIA_API_KEY`                                    | No                  | A fallback model provider                                                    |
| `LOGFIRE_TOKEN`                                     | No                  | Tracing in Logfire                                                           |

`.env` is never committed. A new name always goes into `.env.example` in the same PR as the code that reads it.

## API

| Endpoint         | What it does                              |
| ---------------- | ----------------------------------------- |
| `GET /health`    | Is the backend up?                        |
| `POST /upload`   | A file in, its document id out            |
| `POST /youtube`  | A YouTube link in, its document id out    |
| `GET /documents` | The uploaded documents and their status   |
| `POST /ask`      | A question in, an answer with sources out |

Try them at <http://localhost:8000/docs>.

## Development

The project is one Python package with [uv](https://docs.astral.sh/uv/), with a dependency group per container.

```bash
uv sync                          # install everything
uv run pytest                    # the tests, no keys needed
uv run ruff check .              # lint
uv run ruff format --check .     # formatting
```

The Postgres tests are skipped without a database. Start Postgres with `docker compose up -d postgres` and run them with `uv run --env-file .env pytest`.

CI runs ruff and pytest on every pull request.

## Documentation

| Guide                                                                         | What it covers                                                 |
| ----------------------------------------------------------------------------- | -------------------------------------------------------------- |
| [Git workflow](docs/guide/01_git_workflow.md)                                 | Branches, commits, pull requests and how to get out of trouble |
| [uv guide](docs/guide/02_uv_guide.md)                                         | Dependency groups and keeping your environment in sync         |
| [Repo structure](docs/guide/03_repo_structure.md)                             | Where everything lives and who may import what                 |
| [Way of working](docs/guide/04_way_of_working.md)                             | How the four of us work together                               |
| [Roadmap](docs/guide/00_roadmap.md)                                           | The phases and the tracks                                      |
| [Quick commands](docs/quick_commands.md)                                      | The commands we use every day                                  |
| [Chunking](docs/chunking_logic.md)                                            | How text is split into chunks, and why they overlap            |
| [PDF loader](docs/pdf_loader.md) and [YouTube loader](docs/youtube_loader.md) | How each source becomes text                                   |
| [Frontend](docs/frontend.md)                                                  | The Streamlit pages                                            |
| [Logfire tracing](docs/logfire.md)                                            | How to see what happens inside one question                    |

## Team

| Name                            | GitHub                                                   |
| ------------------------------- | -------------------------------------------------------- |
| Aira Franco                     | [@Akina-Aoki](https://github.com/Akina-Aoki)             |
| Christoffer Carlsson            | [@christocar](https://github.com/christocar)             |
| Johnny Hyytiäinen               | [@JohnnyHyytiainen](https://github.com/JohnnyHyytiainen) |
| Putu Indira Mahadiva Arysaputri | [@indiramahadiva](https://github.com/indiramahadiva)     |
