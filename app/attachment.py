from uuid import UUID

from helios.database import Model


class Attachment(Model):
	table = "attachments"

	storage_key: str
	filename: str
	content_type: str
	size: int
	pin_id: UUID
