from dataclasses import dataclass

from helios.view import Component

from app import Attachment


@dataclass
class AttachmentRow:
	"""A saved attachment in the pin form, with the name its field shows."""

	attachment: Attachment
	name: str


class PinAttachments(Component):
	template = "pins/attachments"

	rows: list[AttachmentRow]
