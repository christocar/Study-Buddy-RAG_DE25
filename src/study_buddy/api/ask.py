from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from study_buddy.models import Answer
from study_buddy.qa.pipeline import answer_question

router = APIRouter(tags=["ask"])


class AskRequest(BaseModel):
    """The JSON body Streamlit sends: {"question": "..."}."""

    question: str = Field(min_length=1)


# plain def, not async: the chain waits for Grunden, LanceDB, Postgres and the
# model, so FastAPI runs this in a thread of its own
@router.post("/ask")
def ask(request: AskRequest) -> Answer:
    # A question with only spaces passes min_length. It is the user's mistake,
    # so it is stopped here with a 400. Everything after this line is our side:
    # any error in the chain is left alone and becomes a 500.
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="The question is empty.")

    return answer_question(request.question)
