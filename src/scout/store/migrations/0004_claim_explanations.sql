-- Store claim reasons/explanation for the trace UI.

ALTER TABLE document_claims ADD COLUMN reasons_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE document_claims ADD COLUMN explanation TEXT NOT NULL DEFAULT '';
