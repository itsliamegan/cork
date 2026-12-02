from helios.database import Model


class DeletedAttachment(Model):
	table = "deleted_attachments"

	storage_key: str
