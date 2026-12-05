-- Manual FX rate to the user's base currency. 1 means no conversion.

ALTER TABLE offers ADD COLUMN fx_rate REAL NOT NULL DEFAULT 1;
