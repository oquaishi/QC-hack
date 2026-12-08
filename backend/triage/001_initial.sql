CREATE TABLE triage_documents (
    document_id text PRIMARY KEY,
    title text NOT NULL,
    source_revision text NOT NULL
);
CREATE TABLE triage_sections (
    section_id text PRIMARY KEY,
    document_id text NOT NULL REFERENCES triage_documents(document_id),
    component text NOT NULL CHECK (component IN
        ('transactions', 'rewards', 'recommendations', 'cart_scan', 'store_detection')),
    symptom text NOT NULL,
    applies_when text NOT NULL,
    excerpt text NOT NULL,
    check_id text NOT NULL UNIQUE,
    first_check text NOT NULL,
    review_boundary text NOT NULL,
    sources jsonb NOT NULL
);
CREATE TABLE triage_tickets (
    ticket_id uuid PRIMARY KEY,
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 200),
    description text NOT NULL CHECK (length(btrim(description)) BETWEEN 1 AND 8000),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE triage_results (
    ticket_id uuid PRIMARY KEY REFERENCES triage_tickets(ticket_id),
    disposition text NOT NULL CHECK (disposition IN ('recommended', 'needs_review')),
    response jsonb NOT NULL,
    provider text NOT NULL,
    prompt_version text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (response->>'ticket_id' = ticket_id::text),
    CHECK (response->>'disposition' = disposition)
);
