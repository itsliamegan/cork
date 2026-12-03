from datetime import datetime

from helios.database import Model, Store

from app.uploads import Uploads


class DeletedAttachment(Model):
	table = "deleted_attachments"

	storage_key: str

	@classmethod
	def purge(cls, store: Store, uploads: Uploads, before: datetime):
		"""Delete the file and record of each attachment deleted before `before`."""

		for record in store.query(cls).where({"created_at <": before}).all():
			# Delete the file before the record so that the records remain in case
			# it fails.
			uploads.delete(record.storage_key)
			store.delete(record)
