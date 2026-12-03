from helios.view import Component

from app import Attachment


class PinAttachments(Component):
	template = "pins/attachments"

	attachments: list[Attachment]
