CREATE TABLE links (
	id TEXT PRIMARY KEY,
	created_at TEXT NOT NULL,
	url TEXT NOT NULL,
	pin_id TEXT NOT NULL REFERENCES pins (id) ON DELETE CASCADE
) STRICT;

CREATE INDEX links_pin_id ON links (pin_id);

INSERT INTO links (id, created_at, url, pin_id)
SELECT
	-- A version 4 UUID in lowercase hyphenated text. The UUID codec rejects
	-- any other spelling, and only when a page first loads the link.
	-- `random() & 3` picks the variant digit, because `abs(random())`
	-- overflows on the smallest 64-bit integer.
	lower(
		hex(randomblob(4)) || '-' ||
		hex(randomblob(2)) || '-' ||
		'4' || substr(hex(randomblob(2)), 2) || '-' ||
		substr('89ab', 1 + (random() & 3), 1) || substr(hex(randomblob(2)), 2) || '-' ||
		hex(randomblob(6))
	),
	created_at,
	url,
	id
FROM pins
WHERE url IS NOT NULL;

ALTER TABLE pins DROP COLUMN url;
