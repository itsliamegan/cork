from uuid import UUID

from helios.app import Context
from helios.auth import Authenticator
from helios.database import Store
from helios.http import Request, Response

from app import Access, Attachment, User
from app.uploads import Uploads

# Browsers display these without running scripts. Any other type, such as HTML
# or SVG, could run its scripts on this origin, so it downloads.
INLINE_TYPES = {
	"application/pdf",
	"image/png",
	"image/jpeg",
	"image/gif",
	"image/webp",
}


def show(request: Request, context: Context, id: UUID) -> Response:
	store = context.get(Store)
	auth = context.get(Authenticator[User])
	uploads = context.get(Uploads)

	attachment = store.find_one(Attachment, id)
	Access(store, auth.user).find_pin(attachment.pin_id)
	content = uploads.get(attachment.storage_key)

	if attachment.content_type in INLINE_TYPES:
		disposition = "inline"
	else:
		disposition = "attachment"
	return Response.file(
		content,
		str(attachment.filename),
		attachment.content_type,
		disposition=disposition,
	)
