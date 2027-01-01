-- Creates all nine tables. docs/data-formats.md explains the formats.
-- Once this is merged, do not edit it. Add a new numbered file instead.

CREATE EXTENSION IF NOT EXISTS vector;

-- The made-up companies that send tickets.
CREATE TABLE customers (
    id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE
);

-- Support staff who sign in, not customers.
CREATE TABLE users (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email         text NOT NULL UNIQUE,
    password_hash text NOT NULL,
    role          text NOT NULL CHECK (role IN ('agent', 'admin'))
);

-- New questions. Treat subject and body as untrusted text.
CREATE TABLE tickets (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id     bigint NOT NULL REFERENCES customers (id),
    subject         text NOT NULL,
    body            text NOT NULL,
    status          text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    product_version text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- Help articles and past tickets. Their text is in chunks.
CREATE TABLE documents (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id         text NOT NULL UNIQUE,
    type              text NOT NULL CHECK (type IN ('help_article', 'past_ticket')),
    title             text NOT NULL,
    source_url        text,
    licence           text NOT NULL,
    product_version   text,
    source_created_at timestamptz,
    visibility        text NOT NULL CHECK (visibility IN ('public', 'private')),
    customer_id       bigint REFERENCES customers (id),
    -- A private document must have an owner, and a public one must not.
    CONSTRAINT private_has_owner CHECK ((visibility = 'private') = (customer_id IS NOT NULL))
);

-- Small pieces of documents. The embedding column comes in a later migration.
CREATE TABLE chunks (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id   bigint NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    position      integer NOT NULL CHECK (position >= 0),
    text          text NOT NULL,
    -- PostgreSQL fills this in from text, for keyword search.
    search_vector tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
    UNIQUE (document_id, position)
);

CREATE INDEX chunks_search_vector_index ON chunks USING gin (search_vector);

-- Replies written by the model.
CREATE TABLE drafts (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id       bigint NOT NULL REFERENCES tickets (id),
    text            text NOT NULL,
    model           text NOT NULL,
    confidence_note text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- The evidence behind a draft. The quote stays even if its chunk is deleted.
CREATE TABLE citations (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    draft_id       bigint NOT NULL REFERENCES drafts (id),
    chunk_id       bigint REFERENCES chunks (id) ON DELETE SET NULL,
    quoted_passage text NOT NULL
);

-- Changes waiting for a person. ticket_id is empty for create_ticket.
CREATE TABLE proposed_actions (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id  bigint REFERENCES tickets (id),
    tool       text NOT NULL,
    arguments  jsonb NOT NULL,
    status     text NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending', 'rejected', 'done', 'failed')),
    created_at timestamptz NOT NULL DEFAULT now()
);

-- What happened. user_id is empty if the system did it.
CREATE TABLE action_logs (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id            bigint REFERENCES users (id),
    proposed_action_id bigint REFERENCES proposed_actions (id),
    event              text NOT NULL,
    details            jsonb NOT NULL DEFAULT '{}',
    created_at         timestamptz NOT NULL DEFAULT now()
);
