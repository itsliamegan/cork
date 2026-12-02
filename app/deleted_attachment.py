from helios.database import Model


class DeletedAttachment(Model):
	"""Records the stored file of a deleted attachment until the file is purged.

	`created_at` is when the attachment was deleted.
	"""

	table = "deleted_attachments"

	storage_key: str
