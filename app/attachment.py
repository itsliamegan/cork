from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from helios.database import Model, Store
from helios.database.codec import Codec, Scalar

from app.uploads import Uploads

if TYPE_CHECKING:
	from app.access import Access
	from app.pin import Pin


class Attachment(Model):
	table = "attachments"

	@dataclass
	class Filename:
		"""A filename split into the stem a user edits and its extension.

		`extension` is empty or starts with the last dot of the filename.
		"""

		stem: str
		extension: str

		@classmethod
		def parse(cls, text: str) -> Attachment.Filename:
			# A leading dot starts a hidden file's stem, such as ".bashrc", and
			# not its extension.
			dot = text.rfind(".")
			if dot > 0:
				return cls(text[:dot], text[dot:])
			else:
				return cls(text, "")

		def with_stem(self, stem: str) -> Attachment.Filename:
			"""Return this filename under `stem`, keeping its extension.

			A `stem` that already ends with the extension, in any case, is taken
			without it.
			"""

			end = len(stem) - len(self.extension)
			if stem[end:].casefold() == self.extension.casefold():
				return type(self)(stem[:end], self.extension)
			else:
				return type(self)(stem, self.extension)

		def __str__(self) -> str:
			return self.stem + self.extension

	storage_key: str
	filename: Filename
	content_type: str
	size: int
	pin_id: UUID

	@classmethod
	def retain(cls, store: Store, access: Access, pin: Pin, stems: dict[UUID, str]):
		"""Give each attachment of `pin` in `stems` its stem, and delete the rest.

		Attachments that `stems` leaves out are deleted, including any attached
		earlier in the same request, so attach files after calling this.
		"""

		from app.access import NotPermitted

		if not pin.is_editable_by(access):
			raise NotPermitted(pin)

		store.load(pin, "attachments")
		for attachment in pin.attachments:
			stem = stems.get(attachment.id)
			if stem is None:
				store.delete(attachment)
			else:
				filename = attachment.filename.with_stem(stem)
				if filename != attachment.filename:
					store.update(attachment, filename=filename)

	@classmethod
	def attach(
		cls,
		store: Store,
		uploads: Uploads,
		access: Access,
		pin: Pin,
		files: list[tuple[Attachment.Filename, bytes, str]],
	):
		"""Attach each of `files` to `pin`.

		Each of `files` is a filename, the file's content, and its content type.
		The bucket receives each file's content before its record is created, so
		a failed `put` leaves no record behind.
		"""

		from app.access import NotPermitted

		if not pin.is_editable_by(access):
			raise NotPermitted(pin)

		for filename, content, content_type in files:
			storage_key = str(uuid4())
			uploads.put(storage_key, content)
			store.create(
				cls,
				storage_key=storage_key,
				filename=filename,
				content_type=content_type,
				size=len(content),
				pin_id=pin.id,
			)


class Codec(Codec):
	converts = Attachment.Filename

	def encode(self, value: Attachment.Filename) -> Scalar:
		return str(value)

	def decode(self, value: Scalar) -> Attachment.Filename:
		if not isinstance(value, str):
			raise TypeError(f"expected a string, got {type(value).__name__}")
		return Attachment.Filename.parse(value)
