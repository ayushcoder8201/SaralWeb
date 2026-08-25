-- Schema Initialization for Persistent Priority Queue
-- PostgreSQL 12+ Compatible

CREATE TABLE IF NOT EXISTS priority_queue_items (
    id SERIAL PRIMARY KEY,
    value TEXT NOT NULL,
    priority DOUBLE PRECISION NOT NULL,
    sequence_number BIGSERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Index to optimize relational sequence and priority lookups
CREATE INDEX IF NOT EXISTS idx_priority_sequence 
ON priority_queue_items (priority ASC, sequence_number ASC);

CREATE INDEX IF NOT EXISTS idx_sequence_number 
ON priority_queue_items (sequence_number ASC);
