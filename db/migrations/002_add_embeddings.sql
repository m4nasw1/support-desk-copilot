-- Adds the numbers that let us search by meaning.
-- 384 is the size that the bge-small-en-v1.5 model produces. Another model may
-- need another size. If we change models, a new migration must empty this column.
-- It is empty until scripts/ingest.py fills it in.

ALTER TABLE chunks ADD COLUMN embedding vector(384);
