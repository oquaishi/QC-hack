ALTER TABLE triage_sections ADD COLUMN heading text NOT NULL DEFAULT '';
UPDATE triage_sections s SET heading = d.title
FROM triage_documents d WHERE s.document_id = d.document_id;
ALTER TABLE triage_sections ADD COLUMN search_vector tsvector
GENERATED ALWAYS AS (
    setweight(to_tsvector('english', heading), 'A') ||
    setweight(to_tsvector('english', symptom), 'B') ||
    setweight(to_tsvector('english', excerpt || ' ' || applies_when || ' ' || first_check), 'C')
) STORED;
CREATE INDEX triage_sections_search_idx ON triage_sections USING gin(search_vector);
