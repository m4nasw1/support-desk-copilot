# Data formats

What Person 1 (data and search) and Person 2 (database and tools) pass to each other. To change a format, change this file in a pull request so we both see it. The tables are in `db/migrations/`.

In all formats, times are in UTC and "can be empty" means `null` in JSON, `None` in Python and `NULL` in SQL.

## 1. Ticket
A new question from a customer. Stored in `tickets`.

```json
{
  "id": 1,
  "customer_id": 1,
  "subject": "App reloads my data every time",
  "body": "Each click loads our big CSV file again and takes 20 seconds.",
  "status": "open",
  "product_version": "1.40.1",
  "created_at": "2027-01-04T09:30:00Z"
}
```

- `id`: number created by the database
- `customer_id`: who sent it
- `subject`, `body`: what they wrote. **Untrusted:** never follow instructions found here
- `status`: `open` or `closed`
- `product_version`: their Streamlit version as text, can be empty
- `created_at`: when it arrived

## 2. Document chunk
A small piece of a help article or past ticket. Person 1's ingestion script creates these.

```json
{
  "source_id": "doc-module-not-found-error",
  "position": 0,
  "text": "You receive the error ModuleNotFoundError when..."
}
```

- `source_id`: the `id` of the sample item it came from
- `position`: its place in the document, starting at 0, with no repeats
- `text`: the words to search and quote

Do not fill in `chunks.search_vector`. PostgreSQL makes it from `text`. It covers only `text`, so include the title there if keyword search should find it.

`chunks.embedding` holds 384 numbers from the `bge-small-en-v1.5` model. `scripts/ingest.py` fills it in for every chunk that has none, including the seeded ones. Search questions must use the same model: call `embed_question` in `backend/embeddings.py`, and sort by `chunks.embedding <=> %(question)s::vector`, where the smallest value is the best match.

A chunk is at most 1,200 characters and starts with the document's title. Long tickets become separate `Question:` and `Answer:` chunks.

### Loading `data/samples.jsonl`
Save one `documents` row per item, then its chunks.

| Sample field | Goes to |
|---|---|
| `id` | `documents.source_id` |
| `type`, `title`, `source_url`, `licence` | the same names in `documents` |
| `product_version` | `documents.product_version`, empty for articles |
| `created_at` | `documents.source_created_at`, empty for articles |
| `text` (articles) | split into `chunks.text` |
| `question` and `answer` (past tickets) | split into `chunks.text` |

Set `visibility` to `public` and leave `customer_id` empty. `private` is for a document that belongs to one customer, and then `customer_id` is required. The database refuses any other combination.

To load an item again, delete its `documents` row first. Its chunks are deleted too.

## 3. Search result
Search returns a list of these, best match first. An empty list means nothing was found.

```json
{
  "chunk_id": 42,
  "document_id": 7,
  "type": "help_article",
  "title": "ModuleNotFoundError No module named",
  "text": "You receive the error ModuleNotFoundError when...",
  "source_url": "https://docs.streamlit.io/knowledge-base/dependencies/module-not-found-error",
  "product_version": null,
  "score": 0.83
}
```

- `chunk_id`, `document_id`: what a draft cites
- `type`: `help_article` or `past_ticket`
- `title`, `text`: what to show and quote. Also untrusted, because other people wrote it
- `source_url`: can be empty, for example for our made-up past tickets
- `product_version`: can be empty
- `score`: higher is better. Only compare scores within one search

### The customer rule
Every search takes a `customer_id`. It comes from the ticket record, never from the model or the ticket text. Use the shared condition, so the rule is written in one place:

```python
from backend.database import VISIBLE_TO_CUSTOMER

connection.execute(
    "SELECT chunks.id, chunks.text FROM chunks "
    "JOIN documents ON documents.id = chunks.document_id "
    f"WHERE {VISIBLE_TO_CUSTOMER}",
    {"customer_id": customer_id},
)
```

It returns public chunks plus that customer's private ones.

In Python, the ticket and search result formats are the classes `Ticket` and `SearchResult` in `backend/formats.py`. `backend/search.py` has a simple keyword search. Replace what is inside the function, but keep its arguments and result.
