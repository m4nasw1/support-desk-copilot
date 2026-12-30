# Support Desk Copilot: plan and technical design

Two students, fully remote, 4 January to 28 February 2027. Assumes 10-12 hours per person per week, free or very low-cost tools and basic Python.

## Goal
Read a support ticket, find relevant help material, draft a cited reply, and take actions only after a person approves. Then attack it (prompt injection and others), fix weak spots and measure the difference. Main purpose: resume and interview project.

Not in version one: auto-sending, several products, voice, legal or contract features.

## Core rule
The model proposes, the code checks permissions, a person approves. Prompt wording alone is never the defence.

## How it works
1. A ticket is stored as untrusted text.
2. Search returns help-article and past-ticket chunks, filtered by customer in code.
3. The model drafts a cited reply, or says it does not know.
4. Any change is saved as a proposed action.
5. A person approves, edits or rejects it. Only then does the server carry it out and log it.

## Roles
| Area | Person 1: data and quality | Person 2: platform and tools |
|---|---|---|
| Owns | Ingestion, search, test set, evaluation | Database, MCP server, model loop, review screen, deploy |
| Red-team | Writes attacks | Builds defences |

Each reviews the other's pull requests.

## Weekly plan
| Week | Person 1 | Person 2 | Done when |
|---|---|---|---|
| 1 | Choose source project, check licence, sample data | Repo, Docker Compose, schema | Data formats agreed, both run the app |
| 2 | Clean, chunk, index | Ticket tables, MCP read tools | A client can fetch a ticket and search |
| 3 | Keyword, semantic, combined search; 50 test questions | Model and tools, proposed actions | Cited draft end to end |
| 4 | Baseline search scores, first attack tries | Write tools behind approval, review screen | Approve a draft in the browser |
| 5 | Improve search; 30-50 attacks and normal tickets | Login, logs, finish screen | Attack set runs |
| 6 | Run attacks before fixes | Defences | Baseline recorded; feature freeze |
| 7 | Rerun all evaluations incl. held-out | Deploy, CI | Before/after table |
| 8 | Results write-up | README, diagram, demo video | Both can give a 5-minute demo |

## Working remotely
One GitHub repo, short branches, pull requests reviewed within 24 hours, no direct pushes to main. GitHub Projects board. Daily short message; two calls a week. Docker Compose and a seed script. Secrets only in local .env. Decisions in DECISIONS.md.

## Architecture
- Review screen (Streamlit) talks only to the backend.
- Backend (FastAPI) does search and permission checks, calls the AI model, and runs tool requests through the MCP server.
- MCP server offers limited tools and uses PostgreSQL.
- Ingestion script fills PostgreSQL.
- The model never touches the database directly and cannot approve anything.

## Tech stack
Python 3.11+, FastAPI, Streamlit, PostgreSQL (full-text search, pgvector, reciprocal rank fusion), MCP Python SDK `mcp>=2,<3` (version 2 renamed `FastMCP` to `MCPServer`), a chat model with tool calling and an embedding model (chosen in week 1), Docker Compose, Pytest, GitHub Actions.

Source project candidate: Streamlit. Check docs licence, issue reuse terms and answer quality by 7 January.

## MCP tools
search_past_tickets, get_ticket, create_ticket, update_ticket, check_product_version, draft_reply. Write tools only create a pending action.

## Database
| Table | Main fields | Links to |
|---|---|---|
| customers | id, name (dummy) | |
| users | id, email, password_hash, role | |
| tickets | id, subject, body, status, product_version, created_at | customers |
| documents | id, source_url, type, title, visibility | customers, if private |
| chunks | id, text, position, search_vector, embedding | documents |
| drafts | id, text, model, confidence_note, created_at | tickets |
| citations | id, quoted_passage | drafts, chunks |
| proposed_actions | id, tool, arguments, status | tickets |
| action_logs | id, event, details, created_at | users, proposed_actions |

Test questions and attack cases are files in the repo, never indexed.

## Backend
POST /login; GET and POST /tickets; GET /tickets/{id}; POST /tickets/{id}/draft; POST /actions/{id}/decision; GET /logs.

All endpoints except login need a signed-in user. Customer filter comes from the ticket record. Passwords hashed. Model errors change nothing.

## Frontend
Login; ticket list (add ticket); review (ticket, draft, sources, pending actions, approve/edit/reject); activity log. Ticket and draft text shown as plain text.

## Testing
| Test | Passes when |
|---|---|
| Unit (chunking, fusion, permissions) | All pass |
| Integration (endpoints, tools, database) | All pass |
| End to end | Works from a fresh setup |
| Search quality (50-100 questions, top 5) | Scores for all three search types |
| Draft quality | Scored against a written rubric |
| Security (30-50 attacks, repeated) | No unapproved change, no cross-customer data |
| Over-blocking | False refusal rate before and after |

Keep about a third of questions and attacks held back until week 7. Invent 2-3 dummy customers. Model-based tests run on demand.

## If running late
Drop create_ticket, check_product_version and login polish first. Keep approval, evaluation and attacks.
