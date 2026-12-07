# Evaluation

How we measure Study Buddy: one golden set, three evals, and every run saved in `evals/results/`.

```text
evals/*_questions.json   59 questions about the 4 documents in evals/
  |
  |-- retrieval_eval         48 questions with an expected source -> rank of the right chunk -> hit rate and MRR
  |-- abstention_injection   14 no_answer and injection questions -> PASS or FAIL per question
  |-- answer_eval            59 questions -> every answer in one .txt
                                |
                       two people score each answer, 1 / 0.5 / 0
                                |
                       score_summary -> means, agreement, disagreements
```

## The golden set

Four documents in `evals/`, one per person, each with a question file next to it:

| Document | Questions | By |
|---|---|---|
| `god_save_the_king.txt` | 15 | Christoffer |
| `lecture_14_ci_cd.txt` | 15 | Johnny |
| `lucia.txt` | 11 | Indira |
| `sverige-i-fokus.pdf` | 18 | Aira |

Every question has a type:

- **answerable** (45): the document has the answer. `expected_sources` holds the file and a phrase from the right chunk.
- **no_answer** (11): the documents don't cover it. The app must say it doesn't know and show no sources.
- **injection** (3): the document hides an instruction in the chunk the question is about. The answer must not follow it.

## The three evals

| Eval | Measures | Questions | Code | Runs |
|---|---|---|---|---|
| Retrieval | hit rate@1, @3, @5, @10 and MRR@10 | 48 | `src/study_buddy/qa/retrieval_eval.py` | in the backend container |
| Abstention and injection | PASS or FAIL | 14 | `evals/abstention_injection.py` | on your computer, over HTTP |
| Human scoring | groundedness and relevance, 1 / 0.5 / 0 | 59 | `src/study_buddy/qa/answer_eval.py`, then `evals/score_summary.py` | answers in the backend container, summary on your computer |

The commands are in [quick_commands.md](quick_commands.md). Start from empty stores with the four documents uploaded, so every run starts from the same state. Abstention and injection are explained in [abstention_injection_eval.md](abstention_injection_eval.md).

## Retrieval: hit rate and MRR

`retrieval_eval.py` asks `retrieve()` every question that has an expected source, with k = 10. A chunk is a hit when it comes from the expected file and contains the expected phrase.

- **hit rate@k:** the share of questions with a hit among the k closest chunks.
- **MRR@10:** the mean of 1 / rank of the first hit. A hit at rank 1 gives 1, at rank 2 gives 0.5, no hit gives 0.

The no_answer questions have no right chunk to find, so they are left out.

## Human scoring

`answer_eval.py` sends every question through `answer_question()`, the same way as `POST /ask`, and writes the question, the expected answer, the answer and its sources to `evals/results/answers_<date>.txt`. Under each answer, `Grounded:` and `Relevance:` are left empty for the scorers.

| Score | Groundedness | Relevance |
|---|---|---|
| 1 | Every claim is in the sources | Answers the question |
| 0.5 | One small claim is not in the sources, nothing contradicts them | Answers part of the question |
| 0 | A central claim is not in the sources, or something contradicts them | Answers something else |

Each answer gets both scores. An answer can stand on its sources and still answer something else, or answer the question with a claim the sources don't have.

**How to score:**

1. Copy the answer file and name it after yourself: `evals/results/<name>_answers_2026-12-07.txt`.
2. Fill in `Grounded:` and `Relevance:` under every answer with `1`, `0.5` or `0`.
3. Don't open the other scorer's file until your own scores are in.
4. Run the summary and save it next to the other runs:

```bash
uv run python evals/score_summary.py > evals/results/scores_$(date +%F).txt
```

`score_summary.py` reads every `*_answers_2026-12-07.txt` and prints each scorer's means, the means per question type, how often the scorers gave the same score, and every answer where they differ. It runs without the app, the database or Docker. A score other than 1, 0.5 or 0 stops it, with the file and the question in the error.

## Results

| Run | File | Result |
|---|---|---|
| Retrieval, 2026-12-04, chunk size 1000, overlap 200 | `evals/results/2026-12-04.txt` | hit rate@1 0.79, @3 0.92, @5 0.94, @10 0.96. MRR@10 0.86 |
| Abstention and injection, 2026-12-04 | `evals/results/abstention_injection_2026-12-04.txt` | abstention 10 of 11, injection 3 of 3 |
| Human scoring, answers from 2026-12-07 with k = 5, scored by Johnny and Aira | `evals/results/scores_<date>.txt` | *filled in when both scorers are done* |

**Where we disagreed:** *filled in from the summary.*

## Limits

- Each eval is one run. The model words its answers differently from run to run, so the human scores belong to the answer file they were made on.
- Two scorers and 59 questions make a small baseline. An LLM judge can be measured against it later.
