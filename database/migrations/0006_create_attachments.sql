CREATE TABLE attachments (
	id TEXT PRIMARY KEY,
	created_at TEXT NOT NULL,
	storage_key TEXT NOT NULL UNIQUE,
	filename TEXT NOT NULL,
	content_type TEXT NOT NULL,
	size INTEGER NOT NULL,
	pin_id TEXT NOT NULL REFERENCES pins (id) ON DELETE CASCADE
) STRICT;

CREATE INDEX attachments_pin_id ON attachments (pin_id);

CREATE TABLE deleted_attachments (
	id TEXT PRIMARY KEY,
	created_at TEXT NOT NULL,
	storage_key TEXT NOT NULL
) STRICT;

-- A trigger records the deletions that a pin's cascade makes, which
-- application code never sees.
CREATE TRIGGER attachments_deleted AFTER DELETE ON attachments BEGIN
	INSERT INTO deleted_attachments (id, created_at, storage_key)
	VALUES (
		-- A version 4 UUID in lowercase hyphenated text. The UUID codec rejects
		-- any other spelling, and only when it first loads the row.
		-- `random() & 3` picks the variant digit, because `abs(random())`
		-- overflows on the smallest 64-bit integer.
		lower(
			hex(randomblob(4)) || '-' ||
			hex(randomblob(2)) || '-' ||
			'4' || substr(hex(randomblob(2)), 2) || '-' ||
			substr('89ab', 1 + (random() & 3), 1) || substr(hex(randomblob(2)), 2) || '-' ||
			hex(randomblob(6))
		),
		-- `%f` gives seconds with three decimal places, and the datetime codec reads six.
		strftime('%Y-%m-%dT%H:%M:%f', 'now') || '000Z',
		OLD.storage_key
	);
END;
