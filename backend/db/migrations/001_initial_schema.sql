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

CREATE TABLE IF NOT EXISTS tenants (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(200) NOT NULL UNIQUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS companies (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    ruc VARCHAR(11) NOT NULL,
    legal_name VARCHAR(255) NOT NULL,
    tax_regime VARCHAR(32) NOT NULL DEFAULT 'RG',
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, ruc)
);

CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL CHECK (role IN ('admin', 'specialist', 'reviewer', 'client')),
    mfa_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    mfa_secret_encrypted TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tax_periods (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    company_id VARCHAR(36) NOT NULL REFERENCES companies(id),
    period VARCHAR(7) NOT NULL,
    declaration_type VARCHAR(32) NOT NULL DEFAULT 'original',
    version_number INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    closed_at TIMESTAMP,
    approved_by_user_id VARCHAR(36),
    UNIQUE (company_id, period, version_number)
);

CREATE TABLE IF NOT EXISTS rule_versions (
    id VARCHAR(36) PRIMARY KEY,
    rule_id VARCHAR(16) NOT NULL,
    version VARCHAR(16) NOT NULL,
    typology VARCHAR(32) NOT NULL,
    rule_text TEXT NOT NULL,
    source TEXT NOT NULL,
    effective_from DATE NOT NULL,
    effective_to DATE,
    approved_by VARCHAR(128) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (rule_id, version)
);

CREATE TABLE IF NOT EXISTS working_papers (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    tax_period_id VARCHAR(36) NOT NULL REFERENCES tax_periods(id),
    pt_code VARCHAR(16) NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS alerts_log (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36) NOT NULL REFERENCES tenants(id),
    tax_period_id VARCHAR(36) NOT NULL REFERENCES tax_periods(id),
    rule_id VARCHAR(16),
    typology VARCHAR(32) NOT NULL,
    severity VARCHAR(16) NOT NULL CHECK (severity IN ('rojo', 'ambar', 'verde')),
    description TEXT NOT NULL,
    amount_pen NUMERIC(14, 2),
    status VARCHAR(32) NOT NULL DEFAULT 'abierta',
    decision_notes TEXT,
    decided_by_user_id VARCHAR(36),
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(36),
    actor_user_id VARCHAR(36) NOT NULL,
    action VARCHAR(64) NOT NULL,
    resource_type VARCHAR(64) NOT NULL,
    resource_id VARCHAR(64) NOT NULL,
    payload_diff JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
