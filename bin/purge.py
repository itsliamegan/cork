#!/usr/bin/env python

from datetime import UTC, datetime, timedelta

from helios.config import Environment
from helios.database import Database, Registry, Store

from app import DeletedAttachment
from app.config import ENV_FILE
from app.uploads import Uploads
from app.wsgi import Application

# Backups are kept for 30 days (`KEEP_DAYS` in the backup script), so the
# prune on day D + 31 deletes the last backup that can hold an attachment
# deleted on day D. This job can run before that day's prune, so it waits a
# day longer. Change this with the backup retention.
PURGE_AFTER = timedelta(days=32)

if __name__ == "__main__":
	with Application(Environment.load(env_file=ENV_FILE)) as application:
		database = application.container.get(Database)
		uploads = application.container.get(Uploads)
		with database.connection() as connection:
			store = Store(connection, application.container.get(Registry))
			DeletedAttachment.purge(store, uploads, datetime.now(UTC) - PURGE_AFTER)
