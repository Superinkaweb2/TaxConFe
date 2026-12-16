ALTER TABLE normative_chunks
ADD COLUMN IF NOT EXISTS content_tsv tsvector
GENERATED ALWAYS AS (
    to_tsvector('spanish', coalesce(article_ref, '') || ' ' || coalesce(content, ''))
) STORED;

CREATE INDEX IF NOT EXISTS idx_normative_chunks_content_tsv
ON normative_chunks
USING GIN (content_tsv);

DROP FUNCTION IF EXISTS hybrid_match_normative_chunks(text, vector(384), int, float);

CREATE OR REPLACE FUNCTION hybrid_match_normative_chunks(
    query_text text,
    query_embedding vector(384),
    match_count int DEFAULT 12,
    min_similarity float DEFAULT 0.45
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
    WITH vector_hits AS (
        SELECT
            nc.id,
            1 - (nc.embedding <=> query_embedding) AS vec_sim,
            ROW_NUMBER() OVER (ORDER BY nc.embedding <=> query_embedding) AS vec_rank
        FROM normative_chunks nc
        WHERE nc.is_citable = true
          AND nc.hierarchy_level <= 4
          AND nc.embedding IS NOT NULL
          AND (1 - (nc.embedding <=> query_embedding)) >= min_similarity
        LIMIT match_count * 2
    ),
    fts_hits AS (
        SELECT
            nc.id,
            ts_rank_cd(nc.content_tsv, websearch_to_tsquery('spanish', query_text)) AS fts_score,
            ROW_NUMBER() OVER (ORDER BY ts_rank_cd(nc.content_tsv, websearch_to_tsquery('spanish', query_text)) DESC) AS fts_rank
        FROM normative_chunks nc
        WHERE nc.is_citable = true
          AND nc.hierarchy_level <= 4
          AND nc.content_tsv @@ websearch_to_tsquery('spanish', query_text)
        LIMIT match_count * 2
    ),
    combined AS (
        SELECT
            COALESCE(v.id, f.id) AS id,
            COALESCE(v.vec_sim, 0.50) AS base_sim,
            (COALESCE(1.0 / (25 + v.vec_rank), 0.0) * 1.4) + (COALESCE(1.0 / (25 + f.fts_rank), 0.0) * 1.2) AS rrf_score
        FROM vector_hits v
        FULL OUTER JOIN fts_hits f ON v.id = f.id
    )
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
        GREATEST(c.base_sim, c.rrf_score * 10.0)::float AS similarity
    FROM combined c
    JOIN normative_chunks nc ON nc.id = c.id
    ORDER BY c.rrf_score DESC, nc.hierarchy_level ASC
    LIMIT match_count;
$$;

GRANT EXECUTE ON FUNCTION hybrid_match_normative_chunks(text, vector(384), int, float) TO anon, authenticated, service_role;
