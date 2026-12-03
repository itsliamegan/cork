from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from helios.database import Model, Store

from app.uploads import Uploads

if TYPE_CHECKING:
	from app.pin import Pin


class Attachment(Model):
	table = "attachments"

	storage_key: str
	filename: str
	content_type: str
	size: int
	pin_id: UUID

	@classmethod
	def replace(
		cls,
		store: Store,
		bucket: Uploads,
		pin: Pin,
		filenames: dict[UUID, str],
		uploads: list[Upload],
	):
		"""Keep the attachments named in `filenames`, and attach `uploads`.

		Each kept attachment takes its filename from `filenames`. The bucket
		receives each upload's content before its record is created, so a failed
		`put` leaves no record behind.
		"""

		store.load(pin, "attachments")
		for attachment in pin.attachments:
			filename = filenames.get(attachment.id)
			if filename is None:
				store.delete(attachment)
			elif filename != attachment.filename:
				store.update(attachment, filename=filename)

		for upload in uploads:
			storage_key = str(uuid4())
			bucket.put(storage_key, upload.content)
			store.create(
				cls,
				storage_key=storage_key,
				filename=upload.filename,
				content_type=upload.content_type,
				size=len(upload.content),
				pin_id=pin.id,
			)


@dataclass
class Upload:
	"""A file to attach, under the filename it is saved with."""

	filename: str
	content: bytes
	content_type: str
