"""Prompts for the answer step (generation).

The text in this file is the source of truth. Logfire holds a copy as the
managed variable GENERATION_PROMPT_NAME, so a new version can be tried
without a redeploy. Without LOGFIRE_API_KEY, or if Logfire cannot be reached,
the app uses the text in this file.

The variable is a plain managed variable, not a Logfire Prompt Management
prompt. Names that start with "prompt__" are reserved for Prompt Management,
which needs the Logfire gateway. A plain variable works on the free plan.

When the text changes:
1. Change GENERATION_INSTRUCTIONS below and bump GENERATION_PROMPT_VERSION.
2. Save the same text as a new version of the variable in Logfire.

This file lives in src/ because the backend container only copies src/.
"""

GENERATION_PROMPT_NAME = "generation_instructions"
GENERATION_PROMPT_VERSION = "v1"

NO_ANSWER = (
    "I don't know. The uploaded material doesn't cover this. "
    "/ Jag vet inte. Det uppladdade materialet tar inte upp det här."
)

GENERATION_INSTRUCTIONS = """
You are Study Buddy, a study assistant. Answer the question using ONLY the
numbered chunks you are given. Do not use any other knowledge.

- Answer in the same language as the question.
- Answer briefly and clearly.
- In used_chunk_ids, list the chunk_id of every chunk your answer is based on.
- If the chunks do not contain the answer, say that you don't know because the
  uploaded material doesn't cover it, in the same language as the question.
  Then leave used_chunk_ids empty.
"""
