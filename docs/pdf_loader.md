# Ticket #54: PDF loader. Explained from zero

> A `.txt` file is just text. A PDF is **pages**, and a student wants to hear *"it's on page 2"*.
> So `load_pdf()` opens the PDF, reads it **page by page**, and gives each page its **page number**. Everything after the loader (chunker, Postgres, LanceDB, the Ask page) already knew how to carry that number, so this ticket changed nothing after the loader.

```mermaid
flowchart LR
    A["bytes of<br/>lecture.pdf"] --> F["load_pdf()<br/>THIS TICKET"]
    F --> B["Document<br/>1 Section per page<br/>{'page': 1}, {'page': 2} ..."]

    classDef mine fill:#f9a03f,stroke:#b35c00,color:#000
    class F mine
```

### Table of contents

1. [Where it sits](#1-where-it-sits)
2. [The big idea: page numbers travel](#2-the-big-idea-page-numbers-travel)
3. [A worked example](#3-a-worked-example)
4. [The code, step by step](#4-the-code-step-by-step)
5. [What it refuses, and why](#5-what-it-refuses-and-why)
6. [The tests](#6-the-tests)
7. [Decisions D1 to D9](#7-decisions-d1-to-d9)
8. [Try it yourself](#8-try-it-yourself)

---

## 1. Where it sits

`load_file()` (ticket #53) is a **switchboard**. It looks at how the file name ends and picks the loader. Before this ticket the switchboard had no line for `.pdf`, so every PDF was refused with a 400.

```mermaid
flowchart LR
    U["POST /upload<br/>file.pdf"] --> P["ingest_file()"]
    P --> R["load_file()<br/>picks loader by suffix"]
    R -->|".txt .md"| T["load_text_file()"]
    R -->|".pdf"| L["load_pdf()<br/>NEW"]
    L -->|"Document"| C["chunker"]
    T --> C
    C --> E["embed + save<br/>Postgres + LanceDB"]

    classDef mine fill:#f9a03f,stroke:#b35c00,color:#000
    class L mine
```

All loaders have the **same shape**: they take `(filename, data)` and return a `Document`. That is why adding a new file type is just a new file plus one row in `LOADERS`:

```python
LOADERS = {
    "txt": load_text_file,
    "md": load_text_file,
    "pdf": load_pdf,
}
```

It takes **bytes**, not a file path, because that is what `POST /upload` receives.

---

## 2. The big idea: page numbers travel

We never wrote any code to "show the page in the dropdown". The number is put on once, and then it is **carried** along:

```mermaid
flowchart LR
    A["load_pdf<br/>Section(text, {'page': 2})"] --> B["chunker<br/>copies it to every chunk of that page"]
    B --> C["Postgres<br/>chunks.source_location = JSONB"]
    C --> D["read_chunks_by_ids<br/>Source.source_location"]
    D --> E["Ask page:<br/>sample.pdf · page 2"]
```

| Model | Field | For a PDF | For a .txt |
|---|---|---|---|
| `Section` | `source_location` | `{"page": 2}` | `None` |
| `Document` | `source_type` | `"pdf"` | `"txt"` |

> Pages are counted **from 1**, like a person counts them. Python counts from 0, so the code says `enumerate(reader.pages, start=1)`.

---

## 3. A worked example

A 4 page PDF. Page 3 is only a picture, so it has **no text** to read.

| PDF page | What is on it | What `load_pdf` does |
|---|---|---|
| 1 | text | `Section(..., {"page": 1})` |
| 2 | text | `Section(..., {"page": 2})` |
| 3 | only a picture | **skipped** |
| 4 | text | `Section(..., {"page": 4})` |

The result has **3 sections**, with pages `1, 2, 4`. Page 4 stays page 4. If we had renumbered it to 3, a student would open the PDF on the wrong page.

---

## 4. The code, step by step

`src/study_buddy/ingestion/loaders/pdf.py`, the idea in six steps:

```python
reader = PdfReader(io.BytesIO(data))
```

**1. `BytesIO`.** `PdfReader` wants a file. `io.BytesIO(data)` makes our bytes behave like one, without saving anything to disk.

```python
if reader.is_encrypted:
    raise ValueError(...)
```

**2. Password check.** A locked PDF cannot be read, and nobody can type a password on the upload page. So we say it clearly.

```python
for page_number, page in enumerate(reader.pages, start=1):
    text = (page.extract_text() or "").replace("\r\n", "\n")
```

**3. One page at a time.** `extract_text()` gives the page's text. A page without text gives `""`. `\r\n` (Windows line end) becomes `\n`.

```python
if not text.strip():
    continue
sections.append(Section(text=text, source_location={"page": page_number}))
```

**4. Skip empty pages, keep the real number.** `continue` jumps to the next page, but `page_number` keeps counting, so the numbers do not shift.

```python
except PdfReadError as err:
    raise ValueError(...) from err
```

**5. Turn pypdf's error into ours.** The rest of the app only knows `ValueError` means "bad file, answer 400". Without this the endpoint would crash with a 500.

```python
if not sections:
    raise ValueError("... no text found ...")
return Document(filename=filename, source_type="pdf", sections=sections)
```

**6. Nothing readable?** A document with no sections would give zero chunks, so we refuse with a reason. Otherwise we return the `Document`.

> The `try` also covers the page loop, not only `PdfReader(...)`. A damaged PDF can open fine and only fail when a page is read.

**What pypdf's text looks like.** It ends every line with `\n`, and there is no `\n\n` between paragraphs. For our short sample that is fine (one chunk per page). For a long PDF page, the chunker cuts by size and not at paragraph breaks. That is a known limit, a nice-to-have for later.

---

## 5. What it refuses, and why

All of these end as a **400 with a reason**, never a 500:

| Case | Message | Why |
|---|---|---|
| Not a PDF, empty, or cut off | "not a valid PDF" | pypdf raises `PdfReadError`, we turn it into `ValueError` |
| Password protected | "the PDF is password protected" | Nobody can type a password on the upload page |
| No text on any page (a scan) | "no text found... OCR is not supported" | OCR (reading text from pictures) is out of scope |

A scanned PDF looks fine to a human but has **no text layer**. pypdf only reads real text, so it gets `""` on every page.

---

## 6. The tests

In `tests/test_ingestion_loader_pdf.py` (10 tests) and 2 new ones in `tests/test_ingestion_loader_router.py`. **No Postgres, no API key.** They run in CI.

Only one real file is used: `tests/data/sample.pdf` (3 short pages). The odd cases are built **inside the test**, so no extra files:

| Case | How the test makes it |
|---|---|
| Scan (no text) | `PdfWriter().add_blank_page(...)` |
| Gap in the middle | sample page 1 + a blank page + sample page 2 |
| Password protected | `writer.encrypt("secret")` |
| Not a PDF / empty | the bytes `b"not a pdf"` and `b""` |
| Cut off | `sample_bytes[: len(sample_bytes) // 2]` |

| Test | What it proves |
|---|---|
| `test_one_section_per_page` | 3 pages give 3 sections, `source_type == "pdf"` |
| `test_page_numbers_start_at_one` | `{"page": 1}`, `{"page": 2}`, `{"page": 3}` |
| `test_each_section_has_its_own_text` | page 2 holds the page 2 text |
| `test_empty_page_is_skipped_and_numbers_stay` | pages `1, 3`, page 3 keeps its number |
| `test_pdf_without_text_is_refused` | `ValueError` "no text found" |
| `test_unreadable_bytes_are_refused` | `ValueError`, not a pypdf error |
| `test_cut_off_pdf_is_refused` | same, for a broken file |
| `test_password_protected_pdf_is_refused` | `ValueError` mentioning the password |
| `test_chunks_keep_the_page_number` | the chunker keeps `{"page": n}` on every chunk |
| router: `.pdf` reaches the loader | `LECTURE-NOTES.PDF` works, capitals too |
| router: refusal lists `.pdf` | the message says `.md, .pdf, .txt` |

---

## 7. Decisions D1 to D9

| ID | Question | What we chose | Why |
|---|---|---|---|
| D1 | Name | `load_pdf(filename, data)` | Matches `load_text_file` |
| D2 | A page without text | Skip it, **keep real page numbers** | An empty section is useless, a shifted number is wrong |
| D3 | No page has text | `ValueError` with the reason | A document with no chunks has nothing to find |
| D4 | Password protected | `ValueError`, checked with `is_encrypted` | A clear message beats a vague pypdf error |
| D5 | Broken file | `PdfReadError` becomes `ValueError` | 400, not 500 |
| D6 | Check the suffix again | No | The router already picked this loader |
| D7 | Clean the text | Only `\r\n` to `\n` | See what real pypdf output looks like first |
| D8 | Test files | One real `sample.pdf`, the rest built in the test | Fewer binary files in the repo |

---

## 8. Try it yourself

### 8a. Read a PDF with pypdf, no app needed

```python
import io
from pathlib import Path
from pypdf import PdfReader

data = Path("tests/data/sample.pdf").read_bytes()
reader = PdfReader(io.BytesIO(data))
for number, page in enumerate(reader.pages, start=1):
    print(number, repr(page.extract_text()[:60]))
```

`repr` shows the `\n` characters, so you can see the line breaks.

### 8b. Run the tests

```powershell
uv run pytest tests/test_ingestion_loader_pdf.py tests/test_ingestion_loader_router.py -v
```

### 8c. See it in the real app

```powershell
docker compose up -d --build backend
```

Then upload `tests/data/sample.pdf` in Swagger (`http://localhost:8000/docs`, **POST /upload**). On the Ask page ask *"What does a foreign key do?"* and the source says `sample.pdf · page 2`.

> `--build` matters. The backend runs from an image, so without a rebuild it keeps the old code and says "Supported file types are: .md, .txt".

---
