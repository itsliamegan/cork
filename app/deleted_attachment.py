from datetime import datetime

from helios.database import Model, Store

from app.uploads import Uploads


class DeletedAttachment(Model):
	"""Records the stored file of a deleted attachment until the file is purged.

	`created_at` is when the attachment was deleted.
	"""

	table = "deleted_attachments"

	storage_key: str

	@classmethod
	def purge(cls, store: Store, uploads: Uploads, before: datetime):
		"""Delete the file and record of each attachment deleted before `before`.

		Each file is deleted before its record, so a failure leaves a record for
		every file that may remain.
		"""

		for record in store.query(cls).where({"created_at <": before}).all():
			uploads.delete(record.storage_key)
			store.delete(record)
