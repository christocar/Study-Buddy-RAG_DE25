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
| Human scoring, answers from 2026-12-07 with k = 5, scored by Johnny and Aira | `evals/results/scores_2026-12-07.txt` | Grounded mean: Aira 0.94, Johnny 1.00. Relevance mean: Aira 0.98, Johnny 0.99. Same score on 53 of 59 (grounded) and 57 of 59 (relevance) |

**Where we disagreed:** 8 scores on 6 answers. All 6 are Johnny's lecture questions. On the other 53 answers we gave the same scores.

We settled the 6 answers together, against the lecture transcript `evals/lecture_14_ci_cd.txt`: 3 went Aira's way and 3 went Johnny's. The agreed score is in its own column. Both score files stay as they are, since the two independent scores are what we measured.

| Answer | Aira | Johnny | Agreed | What happened |
|---|---|---|---|---|
| `johnny_03` | G 0, R 0 | G 1, R 1 | G 0, R 0 | The question was if you can deploy to AWS or GCP. The app said "I don't know" and showed no sources. The lecture says it is possible, so the answer is wrong and the question is not answered. |
| `johnny_04` | G 0.5, R 1 | G 1, R 1 | G 1, R 1 | The app says it doesn't know the steps, but it still shows a source. Everything the answer says is in the lecture. The source it shows is why the abstention eval gave a FAIL. |
| `johnny_02` | G 0.5, R 1 | G 1, R 0.5 | G 0.5, R 1 | The answer says the material doesn't define CI/CD. The lecturer says what CI and CD stand for, so that claim is wrong. The rest of the answer explains what CI/CD means and what it does. |
| `johnny_05` | G 0.5, R 1 | G 1, R 1 | G 0.5, R 1 | The answer names the file `CI_CD.yaml`. The lecture makes two files, one for CI and one for CD. |
| `johnny_09` | G 0.5, R 1 | G 1, R 1 | G 1, R 1 | Every step in the answer is in the lecture: the ruleset name, Active, the target on the default branch, approvals for teams, force pushes and up to date. |
| `johnny_13` | G 0.5, R 1 | G 1, R 1 | G 1, R 1 | The lecturer toggles continuous deployment off and on in the Deployment Center, and then the webhook shows up in ACR. |

`johnny_03` is the one that matters most. The answer is in the document, the app did not find it and said "I don't know". We should look at this in the retrieval.

`johnny_04` shows that our rubric is unclear when the app says "I don't know" but still shows sources. We could use a graded score for these, like CRAG.

### What two scorers taught us

Two people with the same rubric still read answers differently. Five things we take with us:

- **Agree on the rubric before the first score.** The rubric is the framework both scorers measure against. Ours says what 1, 0.5 and 0 mean. It has no rule for an "I don't know" that still shows a source (`johnny_04`), or for how much of a two-part question an answer must cover to get relevance 1 (`johnny_02`, where our relevance scores split). Each case like that needs a rule and an example before scoring starts.
- **Blind scoring covers the questions too.** We scored without seeing each other's scores. Johnny also scored his own lecture questions, where he knew the answers. All 6 disagreements are on those questions, and he gave the higher grounded score on all 6. Next time, nobody scores a question they wrote.
- **Context decides the score.** The app answers from the five chunks it gets. We scored with the whole lecture in front of us, and each of us also brought what we remember from it. With different context, two careful people can reach different scores on the same answer. Next time, the answer file shows the chunks under each answer, so the scorers see what the app saw.
- **Check each claim against the source text.** A source tells you where the answer comes from. Grounded means every claim is in that source. In `johnny_05` the source is right and the file name is still wrong.
- **A disagreement can point at the app.** `johnny_03` started as a different score and ended as a retrieval miss.

## Limits

- Each eval is one run. The model words its answers differently from run to run, so the human scores belong to the answer file they were made on.
- Two scorers and 59 questions make a small baseline. An LLM judge can be measured against it later.
- Almost every answer got a 1, so it is easy to agree. 90% and 97% agreement looks better than it is.
- All 6 disagreements are from the same lecture, so we don't know if we would disagree as much on the other documents.
