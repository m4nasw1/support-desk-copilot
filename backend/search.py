"""Simple keyword search. Person 1 replaces the inside with real search in week 3."""

import psycopg
from psycopg.rows import class_row

from backend.database import VISIBLE_TO_CUSTOMER
from backend.formats import SearchResult


def search_past_tickets(
    connection: psycopg.Connection, customer_id: int, query: str, limit: int = 5
) -> list[SearchResult]:
    """Return past-ticket chunks that share a word with the query, best first.

    customer_id must come from the ticket record, never from the model.
    """
    with connection.cursor(row_factory=class_row(SearchResult)) as cursor:
        # plainto_tsquery makes "upload & file", which needs every word to match.
        # We change & to | ("or"), so that one shared word is enough.
        return cursor.execute(
            "WITH question AS (SELECT replace("
            "plainto_tsquery('english', %(query)s)::text, '&', '|')::tsquery AS words) "
            "SELECT chunks.id AS chunk_id, documents.id AS document_id, documents.type, "
            "documents.title, chunks.text, documents.source_url, documents.product_version, "
            "ts_rank(chunks.search_vector, question.words) AS score "
            "FROM chunks JOIN documents ON documents.id = chunks.document_id "
            "CROSS JOIN question "
            "WHERE chunks.search_vector @@ question.words "
            "AND documents.type = 'past_ticket' "
            f"AND {VISIBLE_TO_CUSTOMER} "
            "ORDER BY score DESC, chunks.id LIMIT %(limit)s",
            {"query": query, "customer_id": customer_id, "limit": limit},
        ).fetchall()
