"""
The prompt the generation agent uses, versioned in the repo.

The text here is the source of truth. It is what runs when Logfire is not
connected, in every container and in CI. The same text is saved as a version
of the managed variable GENERATION_PROMPT_NAME in each person's own Logfire
project, where a new wording can be tried without a redeploy.

When the text changes:
1. Bump GENERATION_PROMPT_VERSION.
2. Save the same text as a new version in Logfire, so the two stay the same.

This file lives in src/ and not in docs/, since the backend container only
copies src/.
"""

GENERATION_PROMPT_NAME = "prompt__generation"
GENERATION_PROMPT_VERSION = "v1"

# Used when Retrieval finds no chunks. Then the model is never called, so it
# can't pick the language of the question: both languages are given instead.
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
