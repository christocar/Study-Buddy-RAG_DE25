# retrieval_eval.py
# Code: English
# Comments: English

"""
Evaluation of our retrieval(search function): Hit rate@k & MRR@10 on the golden set.

Run it INSIDE our backend container after the golden docs are uploaded and the evals folder
is copied in with this command:

docker compose cp evals backend:/app/evals

Then save the run as a .txt on your computer as one line in a bash terminal:
docker compose exec -T backend uv run --no-sync
    python -m study_buddy.qa.retrieval_eval > evals/results/<date>.txt
"""

import json
from datetime import date
from pathlib import Path

from study_buddy.embedding.constants import CHUNK_OVERLAP, CHUNK_SIZE
from study_buddy.embedding.embed import get_embedding_client
from study_buddy.models import Source
from study_buddy.qa.retrieval import retrieve
from study_buddy.storage.postgres import get_connection
from study_buddy.storage.vector_store import get_vector_db

EVALS_DIR = Path("evals")
TOP_K = 10
HIT_RATE_KS = (1, 3, 5, 10)


def load_questions(evals_dir: Path) -> list[dict]:
    """
    Function that returns the questions with an expected source
    from every *_questions.json in evals_dir.

    The no_answer questions have an empty expected_sources, so they are left out.
    """
    questions = []
    for path in sorted(evals_dir.glob("*_questions.json")):
        questions.extend(json.loads(path.read_text(encoding="utf-8")))
    return [question for question in questions if question["expected_sources"]]


def first_hit_rank(sources: list[Source], expected_sources: list[dict]) -> int | None:
    """
    Returns the rank (1 = closest) of the first chunk that comes from an
    expected file and contains its phrase. None when no chunk is a hit.
    """
    for rank, source in enumerate(sources, start=1):
        for expected in expected_sources:
            same_file = source.filename == expected["filename"]
            if same_file and expected["phrase"] in source.content:
                return rank
    return None


def hit_rate(ranks: list[int | None], k: int) -> float:
    """
    Share of the questions with a hit at rank k or better.
    """
    hits = [rank for rank in ranks if rank is not None and rank <= k]
    return len(hits) / len(ranks)


def mrr(ranks: list[int | None]) -> float:
    """
    Mean of 1/rank over all questions. A question without a hit adds 0.
    """
    return sum(1 / rank for rank in ranks if rank is not None) / len(ranks)


def main() -> None:
    questions = load_questions(EVALS_DIR)
    if not questions:
        raise SystemExit(
            "No golden questions found in evals/ folder. "
            "Copy the folder into the container first."
        )

    client = get_embedding_client()
    db = get_vector_db()
    ranks = []

    print(
        f"golden set, {date.today()}, k={TOP_K}, "
        f"chunk_size={CHUNK_SIZE}, chunk_overlap={CHUNK_OVERLAP}"
    )
    print()

    with get_connection() as conn:
        for question in questions:
            sources = retrieve(
                question["question"], client=client, db=db, conn=conn, top_k=TOP_K
            )
            rank = first_hit_rank(sources, question["expected_sources"])
            ranks.append(rank)
            # "-" when no chunk in the top k had a hit
            shown = rank if rank is not None else "-"
            print(f"{question['id']:<14} rank {shown:>2}  {question['question']}")

    print()
    print(f"golden set: {len(questions)} questions")
    for k in HIT_RATE_KS:
        print(f"  hit_rate@{k:<5} {hit_rate(ranks, k):.2f}")
    print(f"  mrr@{TOP_K:<10} {mrr(ranks):.2f}")


# Entrypoint for script
if __name__ == "__main__":
    main()
