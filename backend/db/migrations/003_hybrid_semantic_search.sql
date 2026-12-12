CREATE EXTENSION IF NOT EXISTS vector;

ALTER TABLE normative_chunks
DROP COLUMN IF EXISTS embedding;

ALTER TABLE normative_chunks
ADD COLUMN IF NOT EXISTS embedding vector(384);

CREATE INDEX IF NOT EXISTS idx_normative_chunks_embedding_hnsw
ON normative_chunks
USING hnsw (embedding vector_cosine_ops);

DROP FUNCTION IF EXISTS match_normative_chunks(vector(384), int, float);

CREATE OR REPLACE FUNCTION match_normative_chunks(
    query_embedding vector(384),
    match_count int DEFAULT 8,
    min_similarity float DEFAULT 0.48
)
RETURNS TABLE (
    id text,
    document_id text,
    chunk_index int,
    article_ref text,
    content text,
    hierarchy_level int,
    is_citable boolean,
    effective_from date,
    effective_to date,
    similarity float
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        nc.id::text,
        nc.document_id::text,
        nc.chunk_index::int,
        nc.article_ref::text,
        nc.content::text,
        nc.hierarchy_level::int,
        nc.is_citable::boolean,
        nc.effective_from::date,
        nc.effective_to::date,
        (1 - (nc.embedding <=> query_embedding))::float AS similarity
    FROM normative_chunks nc
    WHERE nc.is_citable = true
      AND nc.hierarchy_level <= 4
      AND nc.embedding IS NOT NULL
      AND (1 - (nc.embedding <=> query_embedding)) >= min_similarity
    ORDER BY nc.embedding <=> query_embedding
    LIMIT match_count;
$$;

GRANT EXECUTE ON FUNCTION match_normative_chunks(vector(384), int, float) TO anon, authenticated, service_role;
