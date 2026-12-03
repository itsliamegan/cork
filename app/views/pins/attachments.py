from dataclasses import dataclass

from helios.view import Component

from app import Attachment


@dataclass
class AttachmentRow:
	attachment: Attachment
	stem: str


class PinAttachments(Component):
	template = "pins/attachments"

	rows: list[AttachmentRow]
