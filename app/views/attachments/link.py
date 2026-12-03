from helios.view import Attributes, Component

from app import Attachment


class AttachmentLink(Component):
	"""Links to an attachment's file, which Turbo must not fetch as a page."""

	template = "attachments/link"

	attachment: Attachment
	new_tab: bool = False
	attributes: Attributes = Attributes()
