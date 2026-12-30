# Decisions

Each entry says what we chose and why. Add new ones at the end of the list.

## Decided on 30 December 2026
- **Python 3.14 for both of us.** The same version avoids "works on my computer" problems. The plan first said 3.10+, but the MCP SDK needs 3.11 or newer.
- **MCP Python SDK 2.4.1.** It is within the plan's `mcp>=2,<3` range, and our test tool works with it on a Mac.
- **MCP over stdio for now.** The client starts the server and they exchange messages through its input and output, so there is no extra port. We can review this when we deploy.
- **PostgreSQL 18 with pgvector 1.0.0 in Docker.** One database can hold both our tables and the embeddings, and we both run the same version.
- **venv and pip.** They come with Python, so there is nothing extra to install.
- **Exact package versions in `requirements.txt`.** We both get the same packages, and upgrades are deliberate.

## Still open
- **Chat model:** local (free, no account) or hosted? Suggestion: start local.
- **Embedding model:** suggestion: a small local one. Decide before creating the `chunks` table, because its vector size depends on the model.
- **Source project:** Streamlit is the candidate. Check its docs licence, issue reuse terms and answer quality by 7 January 2027.
