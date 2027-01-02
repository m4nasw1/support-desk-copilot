# Decisions

Each entry says what we chose and why. Add new ones at the end of the list.

## Decided on 30 December 2026
- **Python 3.14 for both of us.** The same version avoids "works on my computer" problems. The plan first said 3.10+, but the MCP SDK needs 3.11 or newer.
- **MCP Python SDK 2.4.1.** It is within the plan's `mcp>=2,<3` range, and our test tool works with it on a Mac.
- **MCP over stdio for now.** The client starts the server and they exchange messages through its input and output, so there is no extra port. We can review this when we deploy.
- **PostgreSQL 18 with pgvector 1.0.0 in Docker.** One database can hold both our tables and the embeddings, and we both run the same version.
- **venv and pip.** They come with Python, so there is nothing extra to install.
- **Exact package versions in `requirements.txt`.** We both get the same packages, and upgrades are deliberate.

## Decided on 31 December 2026
- **Streamlit is the product our support desk answers for.** Its docs are Apache-2.0, its `knowledge-base` articles read like help-desk articles, and its problems are simple enough for us to judge. This is separate from using Streamlit to build our review screen. FastAPI was the main alternative: also open (MIT), but more technical, and its questions are in GitHub Discussions, whose API needs a login.
- **Past tickets come from Streamlit's GitHub issues.** Real support tickets are private. In a random sample of 20 closed issues, 10 had a clear answer by our reading, so we choose tickets by hand. We write new tickets ourselves, for made-up customers.
- **Issue text is probably reusable, but not certainly.** GitHub's terms (D.6) put content added to a licensed repository under that licence, and Apache-2.0 counts issue-tracker messages meant to improve the software as contributions. But authors keep ownership, and a bug report may not count. This is our reading, not legal advice.
- **Collected data stays out of Git.** Our repo is public, so committing issue text would republish it. We commit the script and the list of issue numbers instead.
- **Personal details:** the script removes usernames, emails, home folder names and IP addresses in links. It can miss real names, so a person reads every item. `source_url` still leads to the author, so the data is not anonymous.

## Decided on 1 January 2027
- **Sample data format accepted as it is.** Person 1's fields fit the tables. The agreed formats are in `docs/data-formats.md`.
- **Plain SQL migrations with our own short script.** We can read and explain all of it. Alembic adds SQLAlchemy, which is more to learn, and yoyo is another package. The downside is no automatic undo.
- **The `embedding` column comes later.** Its size depends on the embedding model, which we have not chosen.
- **The database enforces ownership of private documents.** A private document must have a customer and a public one must not, so a loading mistake fails instead of leaking data.
- **Database tests use a separate database.** They are skipped with a message when Docker is off.

## Decided on 2 January 2027
- **Embedding model: `bge-small-en-v1.5`, run on our own computers with `fastembed`.** It is free (MIT licence), needs no account, and no ticket text leaves our computer. On our 20 items and 20 questions written for the purpose, the right item came first for 18 questions, against 19 for `all-MiniLM-L6-v2` and 18 for `granite-embedding-small-english-r2`. That is a tie in such a small test. MiniLM ignores text after 256 tokens and bge-small after 512, so bge-small suits our chunks better. Compare again with the 50 test questions in week 3.
- **We did not test paid models.** OpenAI and Voyage start at $0.02 per million tokens, so our data would cost under a cent. But they need an account, and would send private tickets to another company.
- **Chunks of up to 1,200 characters, with no overlap.** With 1,500, two chunks full of code were too long for the model, which would have ignored their endings. Overlap would repeat text, so we add it only if the search tests show a need.
- **Loading twice is safe.** Unchanged items are skipped. Changed items are deleted and added again, so their chunks get new ids. An item removed from the sample file stays in the database until we delete it.
- **Each MCP server works on one ticket, set by our code.** We start it with `--ticket-id`, and it finds the customer from that ticket. If the model could send a ticket number, a trick in a ticket could make it read another customer's data. The cost is starting a server for each ticket. In week 3 the backend must take the number from the signed-in person's request, never from the model.
- **Keyword search for now.** One shared word is enough to match, so some results are weak. It lives in `backend/search.py`, so Person 1 can replace it in week 3 without changing the tool.
- **`check_product_version` asks PyPI for the newest Streamlit version.** It is free and sends nothing about the ticket. The answer changes with each release, so tests use a fixed version.
- **One search tool, `search_knowledge`, covers help articles and past tickets.** The plan named it `search_past_tickets`, but also said that search returns both. With two tools, the model could pick the wrong one and miss the best answer. The risk is that one type crowds out the other, so check this with the 50 test questions in week 3.

## Still open
- **Stack Overflow as an extra ticket source:** it has 741 `streamlit` questions with an accepted answer. Read its terms first.
- **Chat model:** local (free, no account) or hosted? Suggestion: start local.
