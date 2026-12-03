#!/usr/bin/env python

from datetime import UTC, datetime, timedelta

from helios.config import Environment
from helios.database import Database, Registry, Store

from app import DeletedAttachment
from app.config import ENV_FILE
from app.uploads import Uploads
from app.wsgi import Application

PURGE_AFTER = timedelta(days=32)

if __name__ == "__main__":
	with Application(Environment.load(env_file=ENV_FILE)) as application:
		database = application.container.get(Database)
		uploads = application.container.get(Uploads)
		with database.connection() as connection:
			store = Store(connection, application.container.get(Registry))
			DeletedAttachment.purge(store, uploads, datetime.now(UTC) - PURGE_AFTER)
