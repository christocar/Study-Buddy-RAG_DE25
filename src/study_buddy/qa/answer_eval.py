# answer_eval.py
# Code: English
# Comments: English

"""
Answer evaluation, script writes the answer to every golden question into a .txt file
for the group to score.

Every question goes through our answer_question() function, the same way as POST /ask.
Each scorer fills in grounded and relevance with either 1, 0.5 or 0 in their own copy
of the file without seeing each others scores.

Run it INSIDE the backend container after the gold docs are uploaded and the evals folder
is copied in. Line to run it in a bash terminal:

docker compose exec -T backend uv run --no-sync
    python -m study_buddy.qa.answer_eval > evals/results/answers_<date>.txt
"""

import json
from datetime import date
from pathlib import Path

from study_buddy.qa.pipeline import answer_question
from study_buddy.qa.retrieval import DEFAULT_TOP_K

EVALS_DIR = Path("evals")


def load_all_questions(evals_dir: Path) -> list[dict]:
    """
    Returns every question from every *_questions.json in evals_dir.
    """
    questions = []
    for path in sorted(evals_dir.glob("*_questions.json")):
        questions.extend(json.loads(path.read_text(encoding="utf-8")))
    return questions


def main() -> None:
    questions = load_all_questions(EVALS_DIR)
    if not questions:
        raise SystemExit(
            "No golden questions can be found in the evals/ folder. "
            "Copy the folder into the container first."
        )

    print(f"golden set answers, {date.today()}, k={DEFAULT_TOP_K}")
    print(f"{len(questions)} questions. Score grounded and relevance with 1 / 0.5 / 0.")

    for question in questions:
        answer = answer_question(question["question"])
        # The files of the chunks the model says it used
        used_files = sorted({source.filename for source in answer.sources})
        expected = [
            f"{source['filename']}: {source['phrase']}"
            for source in question["expected_sources"]
        ]

        print()
        print(f"=== {question['id']} ({question['type']})")
        print(f"Question:        {question['question']}")
        print(f"Expected answer: {question['expected_answer']}")
        print(f"Expected source: {' | '.join(expected) or '-'}")
        print(f"Answer:          {answer.answer}")
        print(f"Sources used:    {', '.join(used_files) or '-'}")
        print("Grounded:        ")
        print("Relevance:       ")


# Entrypoint for script
if __name__ == "__main__":
    main()
