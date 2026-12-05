-- Offers often expire. Track the decision deadline.

ALTER TABLE offers ADD COLUMN decision_by TEXT NOT NULL DEFAULT '';
