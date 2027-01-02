"""Ingestion tests. They use a fake embedding model, so they need no download."""

import pytest

from backend.database import VISIBLE_TO_CUSTOMER
from scripts.ingest import (
    MAX_CHARS,
    clean,
    fill_embeddings,
    ingest,
    make_chunks,
    split_text,
)

ARTICLE = {
    "id": "doc-caching",
    "type": "help_article",
    "title": "How to cache data",
    "text": "# How to cache data\n\n## Overview\n\nUse `st.cache_data`.",
    "source_url": "https://docs.streamlit.io/caching",
    "licence": "Apache-2.0",
}
TICKET = {
    "id": "issue-5",
    "type": "past_ticket",
    "title": "App is slow",
    "question": "It reloads my file.",
    "answer": "Cache the file.",
    "product_version": "1.40.1",
    "created_at": "2024-01-01T00:00:00Z",
    "source_url": "https://github.com/streamlit/streamlit/issues/5",
    "licence": "Apache-2.0 (assumed)",
}


def fake_embed(texts):
    """Give each text a made-up vector of the right size."""
    return [[float(len(text))] + [1.0] * 383 for text in texts]


def count(db, table):
    return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


# --- Clean ---

def test_personal_details_are_removed():
    text = clean("Mail maria@example.com or ask @maria, see /home/maria/app.py")
    assert "maria" not in text


def test_long_version_list_is_shortened():
    versions = ", ".join(f"1.{n}.0" for n in range(50, 20, -1))
    assert clean(f"Available versions: {versions}") == (
        "Available versions: 1.50.0 and many older versions"
    )
    assert clean("Tried 1.39.0, 1.40.0") == "Tried 1.39.0, 1.40.0"


def test_empty_form_parts_are_removed_but_code_is_kept():
    text = clean("### Code\n\n```Python\n\n```\n\n### Debug\n\n- Browser:\n- Python version: 3.9")
    assert text == "### Debug\n\n- Python version: 3.9"
    assert clean("It broke.\n\n### Debug info\n\n- Browser:") == "It broke."
    code = "```yaml\n- pip:\n\n  - streamlit\n```"
    assert clean(code) == code


# --- Split ---

def test_short_text_stays_whole():
    assert split_text("One.\n\nTwo.", 100) == ["One.\n\nTwo."]


def test_code_block_is_not_cut():
    code = "```python\na = 1\n\nb = 2\n```"
    pieces = split_text(f"{'word ' * 15}\n\n{code}\n\n{'word ' * 15}", 90)
    assert code in pieces


def test_heading_stays_with_its_text():
    pieces = split_text("First part here.\n\n## Solution\n\nDo this thing now.", 35)
    assert pieces == ["First part here.", "## Solution\n\nDo this thing now."]


def test_introduction_stays_with_what_it_introduces():
    pieces = split_text("First part here.\n\n## Fix\n\nFollow these steps:\n\n- Open the app", 45)
    assert pieces == ["First part here.", "## Fix\n\nFollow these steps:\n\n- Open the app"]


def test_heading_stays_with_long_code():
    code = "```\n" + "line\n" * 100 + "```"
    before = "Some text. " * 9 + "End."
    pieces = split_text(f"{before}\n\n### Code\n\n{code}", 200)
    assert pieces[0] == before
    assert pieces[1].startswith("### Code\n\n```\nline")
    assert all(len(piece) <= 200 for piece in pieces)


def test_long_code_is_split_but_still_marked_as_code():
    code = "```python\n" + "\n".join(f"line_{n} = {n}" for n in range(50)) + "\n```"
    pieces = split_text(code, 200)
    assert len(pieces) > 1
    assert all(len(piece) <= 200 for piece in pieces)
    assert all(p.startswith("```python\n") and p.endswith("\n```") for p in pieces)
    for n in range(50):
        assert sum(f"line_{n} =" in piece for piece in pieces) == 1


def test_one_very_long_line_loses_nothing():
    pieces = split_text("x" * 500, 200)
    assert "".join(pieces) == "x" * 500
    assert all(len(piece) <= 200 for piece in pieces)


# --- Make chunks ---

def test_article_chunk_has_the_title_once():
    assert make_chunks(ARTICLE) == ["How to cache data\n\n## Overview\n\nUse `st.cache_data`."]


def test_short_ticket_is_one_chunk():
    assert make_chunks(TICKET) == [
        "App is slow\n\nQuestion: It reloads my file.\n\nAnswer: Cache the file."
    ]


def test_long_ticket_is_split_and_every_chunk_is_labelled():
    chunks = make_chunks(TICKET | {"question": "It is slow today.\n\n" * 200})
    assert len(chunks) > 2
    assert all(len(chunk) <= MAX_CHARS for chunk in chunks)
    assert all(chunk.startswith("App is slow\n\nQuestion: ") for chunk in chunks[:-1])
    assert chunks[-1] == "App is slow\n\nAnswer: Cache the file."


# --- Store ---

def test_items_are_stored_in_our_format(db):
    ingest(db, [ARTICLE, TICKET], fake_embed)
    row = db.execute(
        "SELECT type, title, source_url, licence, product_version, source_created_at::date::text, "
        "visibility, customer_id FROM documents WHERE source_id = 'issue-5'"
    ).fetchone()
    assert row == (
        "past_ticket", "App is slow", TICKET["source_url"], "Apache-2.0 (assumed)",
        "1.40.1", "2024-01-01", "public", None,
    )


def test_running_twice_changes_nothing(db):
    ingest(db, [ARTICLE, TICKET], fake_embed)
    before = db.execute("SELECT * FROM chunks ORDER BY id").fetchall()
    documents = count(db, "documents")

    results, embedded = ingest(db, [ARTICLE, TICKET], fake_embed)

    assert results == {"unchanged": 2}
    assert embedded == 0
    assert count(db, "documents") == documents
    assert db.execute("SELECT * FROM chunks ORDER BY id").fetchall() == before


@pytest.mark.parametrize("change", [{"answer": "Use a cache."}, {"product_version": "1.41.0"}])
def test_changed_item_replaces_the_old_one(db, change):
    ingest(db, [ARTICLE, TICKET], fake_embed)
    documents, chunks = count(db, "documents"), count(db, "chunks")

    results, embedded = ingest(db, [ARTICLE, TICKET | change], fake_embed)

    assert results == {"unchanged": 1, "updated": 1}
    assert embedded == 1
    assert (count(db, "documents"), count(db, "chunks")) == (documents, chunks)


def test_every_chunk_gets_an_embedding_even_the_seeded_ones(db):
    ingest(db, [ARTICLE], fake_embed)
    missing = db.execute("SELECT count(*) FROM chunks WHERE embedding IS NULL").fetchone()[0]
    assert missing == 0
    assert fill_embeddings(db, fake_embed) == 0


def test_search_by_meaning_hides_other_customers_private_chunks(db):
    ingest(db, [ARTICLE], fake_embed)
    question = str(fake_embed(["slow app"])[0])
    for (customer_id,) in db.execute("SELECT id FROM customers").fetchall():
        rows = db.execute(
            "SELECT documents.customer_id FROM chunks "
            "JOIN documents ON documents.id = chunks.document_id "
            f"WHERE {VISIBLE_TO_CUSTOMER} "
            "ORDER BY chunks.embedding <=> %(question)s::vector",
            {"customer_id": customer_id, "question": question},
        ).fetchall()
        assert {row[0] for row in rows} == {None, customer_id}
