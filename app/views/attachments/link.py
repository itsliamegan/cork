from helios.view import Attributes, Component

from app import Attachment


class AttachmentLink(Component):
	template = "attachments/link"

	attachment: Attachment
	attributes: Attributes = Attributes()
