import mimetypes

from helios.url import URL
from helios.view import Helpers

# Built from Python's own table, so a file's type reads the same on every
# machine whatever its system `mime.types` holds.
MIME_TYPES = mimetypes.MimeTypes()


def site(url: URL) -> str:
	if url.host is None:
		return str(url)
	else:
		return url.host.removeprefix("www.")


def file_type(content_type: str) -> str:
	"""Return the short name of `content_type`, such as "PDF", or "File"."""

	extension = MIME_TYPES.guess_extension(content_type)
	if extension is None or content_type == "application/octet-stream":
		return "File"
	else:
		return extension.removeprefix(".").upper()


def file_size(size: int) -> str:
	"""Return `size` in bytes in decimal units, such as "186 KB"."""

	if size < 1_000:
		return f"{size} B"
	elif round(size / 1_000) < 1_000:
		return f"{round(size / 1_000)} KB"
	else:
		return f"{size / 1_000_000:.1f} MB"


helpers = Helpers(
	filters={
		"site": site,
		"file_type": file_type,
		"file_size": file_size,
	},
)
