# Ticket #59: Logfire tracing. Explained from zero

```mermaid
flowchart LR
    Q["A student asks<br/>a question"] --> APP["The backend answers it<br/>in steps"]
    APP --> A["The answer"]
    APP -->|"THIS TICKET: a record of each step,<br/>sent with your write token"| L[("Logfire<br/>a website, your own project")]

    classDef mine fill:#f9a03f,stroke:#b35c00,color:#000
    class L mine
```

### Table of contents

1. [The idea in two minutes](#1-the-idea-in-two-minutes)
2. [The journey of one question](#2-the-journey-of-one-question)
3. [The words you will meet](#3-the-words-you-will-meet)
4. [The token](#4-the-token)
5. [Try it yourself, from zero](#5-try-it-yourself-from-zero)
6. [Reading the Logfire screen](#6-reading-the-logfire-screen)
7. [What we changed in the code](#7-what-we-changed-in-the-code)
8. [The tests](#8-the-tests)
9. [Decisions D1 to D11](#9-decisions-d1-to-d11)
10. [What is not traced, and what to be careful with](#10-what-is-not-traced-and-what-to-be-careful-with)
11. [It does not work. What now?](#11-it-does-not-work-what-now)

---

## 1. The idea in two minutes

When someone asks a question, the app does four things in a row: it turns the question into numbers (embedding), searches LanceDB, reads the text from Postgres, and asks the model. If the answer is slow or wrong, you do not know **which step** it was.

**Tracing** writes down every step of one question: when it started, how long it took, and for the model call, how many tokens it used and what it cost. Logfire is the website where you read those notes.

```mermaid
flowchart LR
    subgraph before["Before this ticket"]
        Q1["question"] --> BB["black box"] --> A1["answer<br/>(why 9 seconds?)"]
    end
    subgraph after["After this ticket"]
        Q2["question"] --> S1["retrieve<br/>1 s"] --> S2["generate<br/>8 s"] --> A2["answer<br/>(the model was slow)"]
    end
```

If you have used a pipeline tool like Airflow or Prefect, it is the same idea as the run history: a **run** that contains **tasks**, each with a duration. Here the run is one question, and the tasks are the steps inside it.

| In a pipeline tool | In Logfire | In our app |
|---|---|---|
| One run | **Trace** | One question |
| A task inside the run | **Span** | `retrieve`, `generate`, the model call |
| Metadata on a task | **Attribute** | `question`, `top_k`, `sources_found` |
| A failed or slow task in the run view | A long or red row in the trace | The step you need to look at |

---

## 2. The journey of one question

This is what happens, in order. The notes go to Logfire at the end, in the background.

```mermaid
sequenceDiagram
    participant S as Student (Ask page)
    participant B as Backend (/ask)
    participant R as retrieve
    participant G as generate (the agent)
    participant L as Logfire

    S->>B: "Which tools does the paper mention?"
    Note over B: span answer_question starts
    B->>R: find the nearest chunks
    Note over R: span retrieve
    R-->>B: 5 chunks
    B->>G: question + the 5 chunks
    Note over G: span generate<br/>agent run, model call, tokens
    G-->>B: answer
    Note over B: all spans end
    B-->>S: answer + sources
    B--)L: the spans, sent with your token
```

The student never waits for Logfire. The backend sends the notes after it has the answer, so a trace can show up a few seconds late.

Here is a real trace of one question, as a tree. Every row is a span, and the indent shows what is inside what:

```text
POST /ask                        9 s     made by FastAPI
└── answer_question              9 s     made by us   (question, top_k)
    ├── retrieve                         made by us   (sources_found)
    └── generate                         made by us   (sources_used)
        └── generation_agent run         made by Pydantic AI
            └── chat claude-haiku-5-5    2,147 tokens in, 256 out
                └── anthropic.messages.create -> 200
```

| Span | Who makes it | What we did for it |
|---|---|---|
| `POST /ask` and `fastapi.*` | FastAPI | Nothing. It appears once Logfire is on |
| `answer_question`, `retrieve`, `generate` | **us** | `logfire.span(...)` in `qa/pipeline.py` |
| `generation_agent run`, `chat ...` | Pydantic AI | One line: `logfire.instrument_pydantic_ai()` |
| `anthropic.messages.create -> 200` | the Anthropic library | Nothing. `200` means the call worked |

> `retrieve` has nothing inside it. The embedding call, LanceDB and Postgres are not traced. You see that the step took time, not what happened inside it.

### A span is a `with` block

If you know indentation, you know spans. In our code every span is a `with logfire.span(...)` block:

```python
with logfire.span("answer_question"):  # span A starts here
    with logfire.span("retrieve"):  # span B starts, inside A
        ...  # span B ends here
    with logfire.span("generate"):  # span C starts, inside A
        ...  # span C ends here
# span A ends here, where the indentation ends
```

| Idea | In the code | In Logfire |
|---|---|---|
| A **span** | One `with` block | One row |
| How long it took | From the `with` line until the indentation ends | The time and the bar on the row |
| A **child span** | A `with` block indented inside another | A row indented under its parent |
| A **trace** | The outermost block and everything inside it | The whole tree for one question |
| An **attribute** | A keyword like `top_k=5`, or `span.set_attribute(...)` | A label in the panel |

As a timeline, the same code looks like this (made-up numbers, only to show the shape):

```text
time →               0s    1s                          9s
answer_question      |==================================|   the outer block
  retrieve           |====|                                  inside it, short
  generate                |==============================|   inside it, long
```

`answer_question` lasts as long as everything inside it. That is why the top row shows about 9 s: it contains `retrieve` and `generate`. If `generate` is the long bar, the model is the slow part.

> **Check yourself:** if we added a fourth block, `with logfire.span("save")`, inside `generate`, where would it show up in the tree? Under `generate`, one level deeper.

---

## 3. The words you will meet

| Word | Plain meaning |
|---|---|
| **Observability** | Being able to look at a running system from the outside and see what it did |
| **Tracing** | One way to get that: record the steps of each request |
| **Trace** | The record of one request, start to end |
| **Span** | One step inside a trace, with a start, an end and a parent. Spans nest |
| **Attribute** | A label on a span: a name and a value, like `top_k = 5` |
| **Instrumentation** | Adding the recording to the code. `instrument_pydantic_ai()` does it for the agent |
| **Logfire** | The website that stores and shows the traces |
| **Write token** | A secret that says "send the notes to **this** project". Like an API key, but only for sending |
| **Environment variable** | A value the program reads from outside the code. Ours lives in `.env`, as `LOGFIRE_TOKEN` |
| **Tokens (in the model)** | Not the same thing as the write token. These are the small pieces of text the model reads and writes. They are what you pay for |

---

## 4. The token

Logfire has to know whose project the notes belong to. The **write token** tells it. It is a **secret**, like an API key, so it goes in `.env` and **never** in the code.

**Everyone in the team has their own Logfire project and their own token**, so running with a token is the normal way to use the app. The free account is for one person, and a shared login would mean a shared password in a chat.

This is how the token gets from your `.env` to Logfire. You never pass it in code: `logfire.configure()` reads it from the environment by itself.

```mermaid
flowchart LR
    E[".env<br/>LOGFIRE_TOKEN=..."] -->|"env_file: .env<br/>in docker-compose.yml"| C["backend container<br/>an environment variable"]
    C -->|"logfire.configure()<br/>reads it"| S["setup_tracing()<br/>runs once at start"]
    S -->|"spans are sent"| L[("Your Logfire project")]

    classDef mine fill:#f9a03f,stroke:#b35c00,color:#000
    class S mine
```

| Step | What happens |
|---|---|
| 1 | You put `LOGFIRE_TOKEN=...` in `.env` (see [section 5](#5-try-it-yourself-from-zero)) |
| 2 | `docker compose up` passes `.env` into the backend container. No change to `docker-compose.yml` was needed |
| 3 | When the app starts, `setup_tracing()` runs `logfire.configure(...)`, which finds the token |
| 4 | Every question after that is sent to **your** project |

### And without a token?

You will not do this in daily work, but the app is built to survive it. The setting is `send_to_logfire="if-token-present"`:

```mermaid
flowchart TD
    S["App starts<br/>setup_tracing() runs once"] --> C{"Is LOGFIRE_TOKEN<br/>set?"}
    C -- yes --> Y["Notes are sent<br/>to your Logfire project"]
    C -- no --> N["Notes are made but thrown away<br/>Nothing leaves the app"]
    Y --> OK["The app works the same"]
    N --> OK

    classDef mine fill:#f9a03f,stroke:#b35c00,color:#000
    class S mine
```

| Where | Why there is no token | What happens |
|---|---|---|
| **GitHub CI** | A secret like yours does not belong in CI | Tests run as before. **CI needs no secret** |
| A new teammate who has not set theirs up yet | They have not made a project | The app works as before. Nothing is sent |

The app never breaks because of a missing token. That is all this side note is for.

---

## 5. Try it yourself, from zero

The first time, in seven steps:

```mermaid
flowchart LR
    A["1. Account"] --> B["2. Project"] --> C["3. Write token"] --> D["4. Put it in .env"]
    D --> E["5. Start the app"] --> F["6. Ask a question"] --> G["7. Find the trace"]
```

### Steps 1 to 4: Logfire and your token

1. **Account.** Go to Logfire (`https://logfire-eu.pydantic.dev` or `https://logfire-us.pydantic.dev`) and sign up. Use the same address every time: an account lives in one region, and the regions are separate.
2. **Project.** Create a project. It is just a folder for your traces, with a name you choose.
3. **Write token.** Select your project in the **Projects** list on the left, then **Settings**, then **Write tokens**, then **New write token**. **Copy it right away.** Logfire shows it once.
4. **`.env`.** Open your `.env` and put the token on the line that is already there. No spaces, no quotes:

```text
LOGFIRE_TOKEN=paste-your-token-here
```

> `.env` is never committed. Do not paste the token in a chat, a PR or a test. If you do by mistake, delete the token in Logfire and make a new one.

### Step 5: start the app

```powershell
docker compose up -d --build
```

`--build` matters. The backend runs from an **image**, which is a copy of the code made at build time. Without a rebuild it keeps the old code and has no tracing.

Check that the container really got your token. This prints only `True` or `False`, never the token:

```powershell
docker compose exec backend python -c "import os; print(bool(os.getenv('LOGFIRE_TOKEN')))"
```

You want `True`.

### Step 6: ask a question

Upload a document if you have none yet. Then open `http://localhost:8501`, go to **Ask**, ask something about it, and click **Ask** once.

### Step 7: find the trace

```mermaid
flowchart LR
    A["Ask page<br/>localhost:8501"] --> B["POST /ask<br/>the backend"]
    B --> C["spans are made<br/>answer_question ..."]
    C -->|"LOGFIRE_TOKEN"| D[("Logfire cloud")]
    D --> E["Live view<br/>in your project"]
```

1. Open Logfire, open your project, and go to **Live**.
2. Set the time range to the last 15 minutes.
3. Find the row `POST /ask` with the tag **`study-buddy`**. Rows are in time order, so a new one is further down.
4. The row is closed. Click the small blue box with a number, or **Expand** above the list.
5. Click the **name** of `answer_question`. A panel opens with its attributes: `question` and `top_k`.
6. Hover over the numbers with arrows on the model call. They show the tokens in and out, and the cost.

---

## 6. Reading the Logfire screen

```mermaid
flowchart TD
    subgraph screen["Logfire: Live view"]
        T["Top: search box and time range<br/>choose: last 15 minutes"]
        L["Middle: one row per span, in time order<br/>a blue box with a number = hidden spans inside"]
        P["Panel: opens when you click a row's name<br/>Attributes, Metrics, Raw Data"]
    end
    T --> L
    L -->|"click the name"| P
```

One row looks like this:

| Part of the row | Example | Meaning |
|---|---|---|
| Time | `13:51:18` | When the span started |
| Service tag | `study-buddy` | Our `service_name`. This is how you find our traces |
| Blue box | `9` | There are 9 spans inside. Click to open |
| Name | `answer_question` | The step |
| Token badge | `↗ 2 147  ↙ 256` | `↗` tokens in (what we sent), `↙` tokens out (what the model wrote) |
| Grey tag | `pydantic-ai` | Which part made the span |
| Bar and time | `9,04s` | How long it took, compared with the others |

The panel for `POST /ask` shows the web request (method, route, status). To see our labels, click `answer_question`, not `POST /ask`.

---

## 7. What we changed in the code

```mermaid
flowchart TD
    M["api/main.py<br/>calls setup_tracing() once"] --> T["tracing.py (new)<br/>configure + instrument"]
    T --> LF["logfire package"]
    P["qa/pipeline.py<br/>3 spans around the steps"] --> LF
    C["tests/conftest.py<br/>quiet_logfire fixture"] --> LF
    X["tests/test_tracing.py (new)"] --> T
    FE["frontend/"] -. "must NOT import it" .-> T

    classDef mine fill:#f9a03f,stroke:#b35c00,color:#000
    class T,P mine
```

| File | Change | In one sentence |
|---|---|---|
| `src/study_buddy/tracing.py` | **new**: `setup_tracing()` | All the Logfire setup, in one place |
| `src/study_buddy/api/main.py` | one import, one call | The app starts here, so tracing starts here |
| `src/study_buddy/qa/pipeline.py` | three spans in `answer_question` | So a trace shows the search and the answer as separate steps |
| `tests/conftest.py` | fixture `quiet_logfire` | Tests never send anything and never warn |
| `tests/test_tracing.py` | **new**, 3 tests | See [section 8](#8-the-tests) |
| `.env.example` | nothing, it already had `LOGFIRE_TOKEN=` | |
| `pyproject.toml` | nothing | `logfire` already came with `pydantic-ai-slim[logfire]`. No new package |

### 7a. `tracing.py`

```python
def setup_tracing() -> None:
    logfire.configure(
        send_to_logfire="if-token-present",
        service_name="study-buddy",
        console=False,
    )
    logfire.instrument_pydantic_ai()
```

| Line | Meaning |
|---|---|
| `logfire.configure(...)` | Turns Logfire on and sets where things go |
| `send_to_logfire="if-token-present"` | Send if there is a token (the normal case). See [section 4](#4-the-token) |
| `service_name="study-buddy"` | The tag you look for in the Live view |
| `console=False` | By default Logfire also prints every span in the terminal, even with no token. We turn that off so `docker compose logs` stays as it was |
| `logfire.instrument_pydantic_ai()` | Records every agent run, model call and token count |

Two things to know. The order matters: `configure()` first, then `instrument_pydantic_ai()`, or you get a warning. And it is a **function**, not code at the top of the file, so importing the file does nothing until someone calls it. Calling it twice is safe.

### 7b. `main.py`

```python
from study_buddy.tracing import setup_tracing

setup_tracing()  # before app = FastAPI(...)
app = FastAPI(title="Study Buddy")
```

Python runs this once, when it loads `main.py`. Docker starts the app with `uvicorn study_buddy.api.main:app`, which loads the file, so tracing starts in Docker too.

> The agent in `qa/generation.py` is created *before* this call, because `main.py` imports it first. It still shows up in the trace, because `instrument_pydantic_ai()` covers agents that already exist. We checked it in a real run.

### 7c. `pipeline.py`

```python
with logfire.span("answer_question", question=question, top_k=top_k):
    with logfire.span("retrieve") as span:
        with get_connection() as conn:
            sources = retrieve(...)
        span.set_attribute("sources_found", len(sources))

    with logfire.span("generate") as span:
        answer = generate(question, sources)
        span.set_attribute("sources_used", len(answer.sources))

    return answer
```

| Piece | Meaning |
|---|---|
| `with logfire.span("name", key=value)` | Opens a span. It closes when the block ends. Everything indented inside is its child |
| `as span` and `span.set_attribute(...)` | Adds a label later, when the value is known, like how many chunks were found |
| `generate` is outside `with get_connection()` | Same as before: the Postgres connection is closed before the model is called |
| An error inside a span | The error goes on as before. `/ask` still gives the same 400 or 500 |

Without Logfire set up, `logfire.span` does nothing. So `answer_question` works the same with or without a token.

### 7d. Who may import `tracing.py`

It sits at the package root, like `models.py`, and imports only `logfire`. No arrow in the layer rules of `03_repo_structure.md` points the wrong way, and the upload side can use it later.

**The frontend must never import it.** The frontend container only installs the `frontend` group, and `logfire` is in `backend`. import-linter does not check this one yet, so it is kept by hand.

---

## 8. The tests

A test is a small program that checks your code does what you say it does. In `tests/test_tracing.py` and `tests/conftest.py`. **No Postgres, no API key, no token.** They run in CI, where there is no token.

For tracing we make three claims. Each test checks one of them:

| We claim | If it were wrong | Test |
|---|---|---|
| `setup_tracing()` works with no token in the environment | CI has no token, so importing `api/main.py` would crash and every check would go red | `test_setup_tracing_works_without_a_token` |
| Calling it twice is safe | A reload or a second call would crash the app | `test_setup_tracing_can_be_called_twice` |
| One question makes three spans, with labels, nested | The tree in Logfire would be flat or missing a part, and **nothing would fail**. You would only notice by looking at the website | `test_answer_question_makes_three_nested_spans` |

The third test is the interesting one. It has three beats:

```text
1. SET UP   Fake the slow parts (Postgres, the model), so the test runs in a blink
2. DO       Call answer_question("What is a primary key?", top_k=3)
3. CHECK    Look at the spans that were collected, and assert:
             - there are exactly three: answer_question, retrieve, generate
             - the labels are there: question, top_k, sources_found, sources_used
             - retrieve and generate have answer_question as their parent
```

The spans are not sent anywhere. `capfire`, a helper that comes with Logfire, is like a mailbox that catches them, so the test can read them. Retrieval and the model are faked like in `test_qa_pipeline.py`.

**The fixture `quiet_logfire`** turns Logfire on once per test run, in a mode that sends nothing and prints nothing. Without it, code that uses a span gives a `LogfireNotConfiguredWarning`, and a run with `--env-file .env` would send test spans to your real project.

Importing `study_buddy.api.main` with no token (what CI does) is covered by the five API test files, which import `app`.

```powershell
uv run pytest tests/test_tracing.py -v
```

---

## 9. Decisions D1 to D11

A decision is a moment where there were **at least two sensible options**. We write down what we picked and why, so the reason is not lost in three weeks, or when someone reviews the project. Four of them have a small story:

| ID | The options | What happened | What we picked |
|---|---|---|---|
| **D2** | Everyone uses their own token, or one shared account | The free account is for one person. A shared account means a shared password in a chat | **Own tokens** |
| **D3** | Let Logfire print spans in the terminal, or turn it off | We ran it, and the terminal filled with span lines. Even with no token it printed. Docker logs would get lines on every question | **Off** (`console=False`) |
| **D10** | Ignore a test warning, hide it everywhere, or fix it in the tests only | One test file passed but warned when run alone | **A test-only fixture** |
| **D11** | Send the prompt text to Logfire, or not | It includes your document chunks, but it is the most useful thing to see | **Yes**, and we document it |

All eleven, with the reason:

| ID | Question | What we chose | Why |
|---|---|---|---|
| D1 | Where does the setup live | `study_buddy/tracing.py` | The upload side may want tracing later, and `ingestion/` must not import from `qa/`. The package root is shared, like `models.py` |
| D2 | One token each, or a shared account | **Own token each** | The free account is for one person. A shared login means a shared password in chat. The code is the same either way |
| D3 | Terminal output | **Off**, `console=False` | We saw it: spans were printed in the terminal, even with no token. That would fill `docker compose logs` and the CI log. Logfire's website shows more anyway |
| D4 | What goes in our own spans | The question text and counts. **No chunk texts, no keys** | The question helps when you read a trace. Counts show what happened without copying content |
| D5 | Which spans we write | `answer_question`, `retrieve`, `generate` | They match the two steps of the chain, so you can see which one was slow. The model call comes from Pydantic AI |
| D6 | Trace uploads too | **Later** | The ticket says questions come first. `setup_tracing()` is general, so it is a small step |
| D7 | Instrument FastAPI and psycopg | **No** | It needs new packages. A request span shows up anyway. Postgres and LanceDB stay inside one `retrieve` span |
| D8 | Where the how-to lives | `docs/logfire.md` | Same place as the other docs |
| D9 | Which token | The **write token** | It is the token for sending data, and the Logfire docs call it that |
| D10 | Warning in tests | Fixture `quiet_logfire` | We found it by running one test file alone: it passed but warned. The Logfire docs advise a fixture for tests. Hiding the warning in `pyproject.toml` would hide it in the real app too |
| D11 | Do the prompt and answer go into the trace | **Yes**, the default | It is the most useful thing to see when an answer looks wrong. It only goes to your own project. See [section 10](#10-what-is-not-traced-and-what-to-be-careful-with) |

---

## 10. What is not traced, and what to be careful with

| What | Status |
|---|---|
| Questions (`/ask`) | traced |
| Uploads (`/upload`, `/youtube`) | **not traced yet** (D6) |
| Inside `retrieve`: embedding, LanceDB, Postgres | not traced (D7). One span, no steps inside |

**The trace contains text.** `instrument_pydantic_ai()` records the full conversation with the model by default. That includes the question **and the document chunks** we put in the prompt (D11). So:

- Do not share your Logfire project with people who should not see your documents.
- Logfire hides some values on its own before sending, like fields that look like passwords or API keys. That is a safety net, not a promise. It does not clean normal text.
- To send no text at all, change the call to `logfire.instrument_pydantic_ai(include_content=False)`. You still get timing, tokens and cost.

**The token must never be** in the code, in a test, in a log, in a commit or in a PR. Before you commit, `git diff --staged` should show no token.

**Optional: to see that the app also works without a token** (this is what CI does), put a `#` at the start of the `LOGFIRE_TOKEN` line in `.env` (do not delete the line), then recreate the backend:

```powershell
docker compose up -d --force-recreate backend
```

Ask a question. It is answered, the backend log stays as it was, and nothing new shows up in Logfire. Remove the `#` and recreate again to get your traces back. `--force-recreate` is needed because a running container keeps the environment it started with.

---

## 11. It does not work. What now?

```mermaid
flowchart TD
    A["No trace in the Live view"] --> B{"Token in the container?<br/>(the True / False command)"}
    B -- "False" --> B1["Fix .env, save, then<br/>docker compose up -d --force-recreate backend"]
    B -- "True" --> C{"The right project<br/>and the right region?"}
    C -- "no" --> C1["Open the project the token was made in,<br/>on the address of your region"]
    C -- "yes" --> D{"Time range wide enough?<br/>Waited about 10 seconds?"}
    D -- "no" --> D1["Choose last 15 minutes, refresh"]
    D -- "yes" --> E["docker compose logs backend<br/>look for the word Traceback"]
```

| Symptom | Likely cause |
|---|---|
| The check prints `False` | `.env` has a `#`, no value, or you did not recreate the backend |
| `True`, but no trace | Wrong project or region, or the time range is too short |
| The trace has no `agent run` | The question found no chunks, so the model was never called |
| You see `POST /ask`, but no `answer_question` | The backend runs an old image. Rebuild with `docker compose up -d --build` |
