import mimetypes

from helios.url import URL
from helios.view import Helpers

MIME_TYPES = mimetypes.MimeTypes()


def site(url: URL) -> str:
	if url.host is None:
		return str(url)
	else:
		return url.host.removeprefix("www.")


def file_type(content_type: str) -> str:
	"""Return the upper-case file extension for `content_type`.

	If the content type has no corresponding extension, return "File" instead.
	"""

	extension = MIME_TYPES.guess_extension(content_type)
	if extension is None or content_type == "application/octet-stream":
		return "File"
	else:
		return extension.removeprefix(".").upper()


def file_size(size: int) -> str:
	"""Return `size` labeled as bytes, kilobytes, or megabytes."""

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
