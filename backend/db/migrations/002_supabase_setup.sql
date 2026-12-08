CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS normative_documents (
    id VARCHAR(36) PRIMARY KEY,
    source_name VARCHAR(64) NOT NULL,
    source_url TEXT,
    norm_number VARCHAR(128) NOT NULL,
    title TEXT NOT NULL,
    published_date DATE,
    effective_from DATE,
    effective_to DATE,
    hierarchy_level INTEGER NOT NULL CHECK (hierarchy_level BETWEEN 1 AND 5),
    is_citable BOOLEAN NOT NULL DEFAULT TRUE,
    content_hash VARCHAR(64) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS normative_chunks (
    id VARCHAR(36) PRIMARY KEY,
    document_id VARCHAR(36) NOT NULL REFERENCES normative_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    article_ref VARCHAR(128),
    content TEXT NOT NULL,
    hierarchy_level INTEGER NOT NULL CHECK (hierarchy_level BETWEEN 1 AND 5),
    is_citable BOOLEAN NOT NULL DEFAULT TRUE,
    effective_from DATE,
    effective_to DATE,
    embedding vector(1024)
);

CREATE INDEX IF NOT EXISTS idx_normative_chunks_embedding
    ON normative_chunks USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS dataset_entrenamiento (
    id VARCHAR(36) PRIMARY KEY,
    question TEXT NOT NULL,
    retrieved_chunk_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    model_response TEXT NOT NULL,
    curated_response TEXT,
    verified_legal_basis JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    reviewer_user_id VARCHAR(36),
    exported_batch_version VARCHAR(32),
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

ALTER TABLE normative_documents DISABLE ROW LEVEL SECURITY;
ALTER TABLE normative_chunks DISABLE ROW LEVEL SECURITY;
ALTER TABLE dataset_entrenamiento DISABLE ROW LEVEL SECURITY;

GRANT USAGE ON SCHEMA public TO anon, authenticated;
GRANT ALL ON TABLE normative_documents TO anon, authenticated;
GRANT ALL ON TABLE normative_chunks TO anon, authenticated;
GRANT ALL ON TABLE dataset_entrenamiento TO anon, authenticated;
