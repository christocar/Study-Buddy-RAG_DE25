"""
Generation: the agent answers the question from the retrieved chunks only.

The agent gets the question and the chunks, each marked with its chunk_id.
It returns its answer and the chunk ids it used. The code then picks those
chunks from the ones Retrieval found, so a source can never be made up:
an id the agent invents, that was not among the chunks, is dropped.

No chunks at all means there is nothing to answer from. Then the agent is
not called, and the answer says so straight away.

The instructions are a versioned prompt (qa/prompts.py). They are fetched with
logfire.var() for every question: with LOGFIRE_API_KEY set, the version served
from your Logfire project is used, without it the text in the repo. The span
"generate answer" records which version answered.

The agent is created once, when the module is imported. defer_model_check
waits with the model and its API key until the first question, so importing
this module in CI needs no key. Tests swap the model with
generation_agent.override(model=TestModel(...)).
"""

import os

import logfire
from pydantic import BaseModel
from pydantic_ai import Agent

from study_buddy.models import Answer, Source
from study_buddy.qa.agent import DEFAULT_MODEL
from study_buddy.qa.prompts import (
    GENERATION_INSTRUCTIONS,
    GENERATION_PROMPT_NAME,
    GENERATION_PROMPT_VERSION,
    NO_ANSWER,
)

# The prompt as a Logfire managed variable. The repo text is the default, so
# it is used whenever Logfire has no value: no key, no network, or no version.
generation_prompt = logfire.var(
    name=GENERATION_PROMPT_NAME,
    type=str,
    default=GENERATION_INSTRUCTIONS,
)


class AgentReply(BaseModel):
    """What the agent hands back: its answer and the chunks it used."""

    answer: str
    used_chunk_ids: list[int]


generation_agent = Agent(
    os.getenv("LLM_MODEL", DEFAULT_MODEL),
    output_type=AgentReply,
    defer_model_check=True,
)


def format_chunks(sources: list[Source]) -> str:
    """Write the chunks as numbered text blocks the agent can refer to."""
    blocks = []
    for source in sources:
        location = f", {source.source_location}" if source.source_location else ""
        blocks.append(
            f"[chunk_id={source.chunk_id}] ({source.filename}{location})\n"
            f"{source.content}"
        )
    return "\n\n".join(blocks)


def generate(question: str, sources: list[Source]) -> Answer:
    """
    Answer the question from the sources only, and return an Answer.

    Answer.sources holds the chunks the agent says it used, in the order
    Retrieval found them (closest first). With no sources, the agent is not
    called and the answer is NO_ANSWER.
    """
    if not sources:
        return Answer(answer=NO_ANSWER, sources=[])

    prompt = f"Question: {question}\n\nChunks:\n\n{format_chunks(sources)}"

    # The with block tags every span inside it with the prompt version Logfire
    # served. The span adds the repo version and where the text came from:
    # "code_default" means the repo text, anything else means Logfire.
    with (
        generation_prompt.get() as instructions,
        logfire.span(
            "generate answer",
            prompt_name=GENERATION_PROMPT_NAME,
            repo_prompt_version=GENERATION_PROMPT_VERSION,
            logfire_prompt_version=instructions.version,
            prompt_source=instructions.reason,
        ),
    ):
        reply = generation_agent.run_sync(
            prompt, instructions=instructions.value
        ).output

    used = set(reply.used_chunk_ids)
    return Answer(
        answer=reply.answer,
        sources=[source for source in sources if source.chunk_id in used],
    )
