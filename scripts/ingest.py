"""Load the sample data into the database: clean, split into chunks, embed, store.

Run from the project folder, after the migrations: python -m scripts.ingest

It is safe to repeat. Unchanged items are skipped and changed ones are replaced.
"""

import json
import re
import sys
from collections import Counter
from collections.abc import Callable
from datetime import datetime

import psycopg

from backend.database import connect
from scripts.collect_samples import OUTPUT_FILE, remove_personal_details

# The model reads at most 512 tokens (word pieces) and ignores the rest.
# Code uses the most tokens: in our data, about 1,220 characters reach the limit.
MAX_CHARS = 1200

FENCE = "```"  # starts and ends a code block


# --- Clean ---

def clean(text: str) -> str:
    """Remove noise and personal details."""
    text = text.replace("\r\n", "\n")
    # A long list of version numbers says nothing useful. Keep only the first.
    version = r"\d+(?:\.\d+)+"
    text = re.sub(rf"({version})(?:, {version}){{9,}}", r"\1 and many older versions", text)
    # Empty code blocks with their heading, and parts of the bug form left empty.
    text = re.sub(r"(?:^### .*\n+)?^```\w*\n\s*```$", "", text, flags=re.MULTILINE)
    fields = "Streamlit version|Python version|Operating System|Browser"
    text = re.sub(rf"^- (?:{fields}):[ \t]*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^### Debug info\s*\Z", "", text, flags=re.MULTILINE)
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # The collector did this already. Doing it again protects us from other sources.
    return remove_personal_details(text, []).strip()


# --- Split ---

def split_blocks(text: str) -> list[str]:
    """Split text at blank lines, but keep each code block in one piece."""
    blocks, lines, in_code = [], [], False
    for line in text.split("\n"):
        if line.strip().startswith(FENCE):
            in_code = not in_code
        if line.strip() or in_code:
            lines.append(line)
        elif lines:
            blocks.append("\n".join(lines))
            lines = []
    if lines:
        blocks.append("\n".join(lines))
    return blocks


def split_long_block(block: str, limit: int) -> list[str]:
    """Split a block that is too long between lines. Code stays marked as code."""
    if len(block) <= limit:
        return [block]
    lines = block.split("\n")
    start = end = ""
    if lines[0].startswith(FENCE) and lines[-1].strip() == FENCE:
        start, end = lines[0] + "\n", "\n" + FENCE
        lines = lines[1:-1]
    room = limit - len(start) - len(end)
    pieces, current = [], ""
    for line in lines:
        # A single line can be too long as well, so cut it if we must.
        for part in [line[i:i + room] for i in range(0, len(line), room)] or [""]:
            if current and len(current) + 1 + len(part) > room:
                pieces.append(current)
                current = part
            else:
                current = f"{current}\n{part}" if current else part
    pieces.append(current)
    return [start + piece + end for piece in pieces]


def introduces_next(block: str) -> bool:
    """Is this a heading, or a line like "follow these steps:"?"""
    return "\n" not in block and block.startswith("#") or block.endswith(":")


def split_text(text: str, limit: int) -> list[str]:
    """Group blocks into pieces of at most `limit` characters."""
    pieces: list[str] = []
    current: list[str] = []  # the blocks of the piece we are filling
    for block in split_blocks(text):
        # A long block leaves some room, so its heading can stay with it.
        parts = [block] if len(block) <= limit else split_long_block(block, limit * 3 // 4)
        for part in parts:
            if current and len("\n\n".join([*current, part])) > limit:
                # Move headings and introductions along with what they introduce.
                moved: list[str] = []
                while (
                    len(current) > 1
                    and introduces_next(current[-1])
                    and len("\n\n".join([current[-1], *moved, part])) <= limit
                ):
                    moved.insert(0, current.pop())
                pieces.append("\n\n".join(current))
                current = moved
            current.append(part)
    if current:
        pieces.append("\n\n".join(current))
    return pieces


def make_chunks(item: dict) -> list[str]:
    """Turn one sample item into chunks. Each starts with the title."""
    title = clean(item["title"])
    limit = MAX_CHARS - len(title) - 20  # leaves room for the title and label

    if item["type"] == "help_article":
        # The article repeats its title as the first heading, so drop that.
        text = re.sub(r"\A# .*\n+", "", clean(item["text"]))
        return [f"{title}\n\n{piece}" for piece in split_text(text, limit)]

    question = clean(item["question"])
    answer = clean(item["answer"])
    if len(question) + len(answer) <= limit:
        return [f"{title}\n\nQuestion: {question}\n\nAnswer: {answer}"]
    return [f"{title}\n\nQuestion: {piece}" for piece in split_text(question, limit)] + [
        f"{title}\n\nAnswer: {piece}" for piece in split_text(answer, limit)
    ]


# --- Store ---

def store_item(connection: psycopg.Connection, item: dict) -> str:
    """Save one item and its chunks. Return "added", "updated" or "unchanged"."""
    chunks = make_chunks(item)
    created_at = item.get("created_at")
    details = (
        item["type"],
        clean(item["title"]),
        item["source_url"],
        item["licence"],
        item.get("product_version"),
        datetime.fromisoformat(created_at) if created_at else None,
    )
    old = connection.execute(
        "SELECT type, title, source_url, licence, product_version, source_created_at, id "
        "FROM documents WHERE source_id = %s",
        [item["id"]],
    ).fetchone()
    if old:
        old_chunks = connection.execute(
            "SELECT text FROM chunks WHERE document_id = %s ORDER BY position", [old[6]]
        ).fetchall()
        if old[:6] == details and [row[0] for row in old_chunks] == chunks:
            return "unchanged"
        # This deletes its old chunks too.
        connection.execute("DELETE FROM documents WHERE id = %s", [old[6]])

    document_id = connection.execute(
        "INSERT INTO documents (type, title, source_url, licence, product_version, "
        "source_created_at, source_id, visibility) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, 'public') RETURNING id",
        [*details, item["id"]],
    ).fetchone()[0]
    for position, text in enumerate(chunks):
        connection.execute(
            "INSERT INTO chunks (document_id, position, text) VALUES (%s, %s, %s)",
            [document_id, position, text],
        )
    return "updated" if old else "added"


def fill_embeddings(
    connection: psycopg.Connection, embed: Callable[[list[str]], list[list[float]]]
) -> int:
    """Embed every chunk that has no embedding yet. Return how many there were."""
    rows = connection.execute(
        "SELECT id, text FROM chunks WHERE embedding IS NULL ORDER BY id"
    ).fetchall()
    if rows:
        vectors = embed([text for _, text in rows])
        for (chunk_id, _), vector in zip(rows, vectors, strict=True):
            connection.execute(
                "UPDATE chunks SET embedding = %s::vector WHERE id = %s",
                [str(vector), chunk_id],
            )
    return len(rows)


def ingest(
    connection: psycopg.Connection,
    items: list[dict],
    embed: Callable[[list[str]], list[list[float]]],
) -> tuple[Counter, int]:
    """Store all items. Return the result counts and the number of new embeddings."""
    results = Counter(store_item(connection, item) for item in items)
    return results, fill_embeddings(connection, embed)


def main() -> None:
    # Imported here because loading the library is slow and the tests do not need it.
    from backend.embeddings import embed_chunks

    if not OUTPUT_FILE.exists():
        sys.exit("No sample data yet. First run: python scripts/collect_samples.py")
    lines = OUTPUT_FILE.read_text(encoding="utf-8").splitlines()
    items = [json.loads(line) for line in lines]

    try:
        with connect() as connection:  # saves everything at the end, or nothing if it fails
            results, embedded = ingest(connection, items, embed_chunks)
            total = connection.execute("SELECT count(*) FROM chunks").fetchone()[0]
    except (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedColumn):
        sys.exit("The tables are not up to date. First run: python -m scripts.migrate")

    print("Items:", ", ".join(f"{results[key]} {key}" for key in ("added", "updated", "unchanged")))
    print(f"New embeddings: {embedded}. Chunks in the database: {total}.")


if __name__ == "__main__":
    main()
