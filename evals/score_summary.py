# score_summary.py
# Code: English
# Comments: English

"""
Summary of the human scores (#87): groundedness and relevance, 1 / 0.5 / 0.

Each scorer copies the answer file, names it after themselves and fills in
Grounded and Relevance for every answer:
evals/results/<name>_answers_2026-12-07.txt

Needs no app, no database and no container. Run it locally via terminal and save
the run next to the other evals:
uv run python evals/score_summary.py > evals/results/scores_$(date +%F).txt
"""

from pathlib import Path
from statistics import mean

RESULTS_DIR = Path(__file__).parent / "results"
SCORED_FILES = "*_answers_2026-12-07.txt"
MEASURES = ("Grounded", "Relevance")
QUESTION_TYPES = ("answerable", "no_answer", "injection")

# Our three scores that our rubric allows for, written as text in the files
ALLOWED = {"1": 1.0, "0.5": 0.5, "0": 0.0}


# Function for reading scores
def read_scores(path: Path) -> dict[str, dict]:
    """
    Returns the scores in one scored answer file, per question id:
    {"christoffer_01": {"type": "answerable", "Grounded": 1.0, "Relevance": 1.0}}
    A score left empty is left out.
    """
    scores = {}
    question_id = None
    for line in path.read_text(encoding="utf-8").splitlines():
        # "=== christoffer_01 (answerable)" starts a new answer
        if line.startswith("=== "):
            question_id, question_type = line[4:].split(" (")
            scores[question_id] = {"type": question_type.rstrip(")")}

        for measure in MEASURES:
            if line.startswith(f"{measure}:"):
                # "Relevance:       0,5" -> "0.5"
                value = line.split(":", 1)[1].strip().replace(",", ".")
                if not value:
                    continue
                if value not in ALLOWED:
                    raise ValueError(
                        f"{path.name}, {question_id}: {measure} is {value!r}, "
                        "the rubric allows 1, 0.5 or 0"
                    )
                scores[question_id][measure] = ALLOWED[value]
    return scores


def collect(scorers: dict, measure: str, question_type: str | None = None) -> list:
    """
    Every score for one measure from every scorer, for one question type or all
    """
    return [
        answer[measure]
        for scores in scorers.values()
        for answer in scores.values()
        if measure in answer and question_type in (None, answer["type"])
    ]


def average(values: list) -> str:
    """
    The mean with two decimals, or "-" when nobody has scored yet.
    """
    return f"{mean(values):.2f}" if values else "-"


def main() -> None:
    # one file per scorer: "johnny_answers_2026-12-07.txt" -> "johnny"
    files = sorted(RESULTS_DIR.glob(SCORED_FILES))
    scorers = {path.name.split("_answers_")[0]: read_scores(path) for path in files}

    print(f"human scores, {len(scorers)} scorers: {', '.join(scorers)}")
    print()

    # 1: Each scorer, how many answers they scored, and their mean per measure
    for name, scores in scorers.items():
        line = f"{name:<12}"
        for measure in MEASURES:
            values = collect({name: scores}, measure)
            line += f"  {measure.lower()} {average(values)} ({len(values)} scored)"
        print(line)
    print()

    # 2: Everyone together, per question type
    print(f"{'type':<12}  {'grounded':>8}  {'relevance':>9}")
    for question_type in (*QUESTION_TYPES, None):
        grounded = average(collect(scorers, "Grounded", question_type))
        relevance = average(collect(scorers, "Relevance", question_type))
        print(f"{question_type or 'all':<12}  {grounded:>8}  {relevance:>9}")
    print()

    # 3: Agreement answers where every scorer gave the same score
    question_ids = sorted({qid for scores in scorers.values() for qid in scores})
    disagreements = []
    for measure in MEASURES:
        compared = 0
        same = 0
        for qid in question_ids:
            # {"johnny": 1.0, "aira": 0.5}, only the scorers who scored this answer
            given = {
                name: scores[qid][measure]
                for name, scores in scorers.items()
                if measure in scores.get(qid, {})
            }
            # an answer needs two scores to compare
            if len(given) < 2:
                continue
            compared += 1
            if len(set(given.values())) == 1:
                same += 1
            else:
                disagreements.append((qid, measure, given))
        print(f"{measure.lower():<12}  same score on {same} of {compared}")
    print()

    # 4: The answers to talk through
    print(f"disagreements based on scores: {len(disagreements)}")
    for qid, measure, given in disagreements:
        scores_text = " / ".join(f"{name} {score:g}" for name, score in given.items())
        print(f"  {qid:<16} {measure.lower():<10} {scores_text}")


# Entrypoint for script
if __name__ == "__main__":
    main()
