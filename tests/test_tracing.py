"""
Tests for setup_tracing: that Logfire can be turned on with no token, which is
how CI and teammates without a token run the app.
Claude code help
"""

from contextlib import nullcontext

from logfire.testing import CaptureLogfire

from study_buddy.models import Answer, Source
from study_buddy.qa import pipeline
from study_buddy.tracing import setup_tracing


def test_setup_tracing_works_without_a_token(monkeypatch):
    # Pretend there is no token. raising=False because in CI the variable does
    # not exist at all, and delenv would fail on a name that is not there.
    monkeypatch.delenv("LOGFIRE_TOKEN", raising=False)

    # If this raises anything, the test fails. That is the whole check.
    setup_tracing()


def test_setup_tracing_can_be_called_twice(monkeypatch):
    monkeypatch.delenv("LOGFIRE_TOKEN", raising=False)

    # The app and a test client may both call it, so a second call must be safe
    setup_tracing()
    setup_tracing()


SOURCES = [Source(chunk_id=20, filename="keys.md", content="A primary key.")]


def test_answer_question_makes_three_nested_spans(monkeypatch, capfire: CaptureLogfire):
    # Same fakes as tests/test_qa_pipeline.py: no Postgres, no API, no model
    monkeypatch.setattr(pipeline, "get_connection", lambda: nullcontext("conn"))
    monkeypatch.setattr(pipeline, "get_embedding_client", lambda: "client")
    monkeypatch.setattr(pipeline, "get_vector_db", lambda: "db")
    monkeypatch.setattr(pipeline, "retrieve", lambda question, **kwargs: SOURCES)
    monkeypatch.setattr(
        pipeline,
        "generate",
        lambda question, sources: Answer(answer="Unique.", sources=sources),
    )

    pipeline.answer_question("What is a primary key?", top_k=3)

    # capfire collected every span in memory. Index them by name.
    spans = {s["name"]: s for s in capfire.exporter.exported_spans_as_dict()}

    # The three chapters we wrote
    assert set(spans) == {"answer_question", "retrieve", "generate"}

    # The labels (attributes) we attached
    assert (
        spans["answer_question"]["attributes"]["question"] == "What is a primary key?"
    )
    assert spans["answer_question"]["attributes"]["top_k"] == 3
    assert spans["retrieve"]["attributes"]["sources_found"] == 1
    assert spans["generate"]["attributes"]["sources_used"] == 1

    # Nesting: retrieve and generate sit INSIDE answer_question
    parent_id = spans["answer_question"]["context"]["span_id"]
    assert spans["retrieve"]["parent"]["span_id"] == parent_id
    assert spans["generate"]["parent"]["span_id"] == parent_id
