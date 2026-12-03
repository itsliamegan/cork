from pathlib import PurePath
from uuid import UUID

from helios import http
from helios.app import Context
from helios.auth import Authenticator
from helios.database import NotFoundError, Store
from helios.form import Form, Rules, Submission, Submissions
from helios.form.rule import Distinct, Rule, RuleError
from helios.http import File, Request, Response, Status
from helios.routing import URLs
from helios.url import URL
from helios.view.views import Views

from app import Access, Attachment, Board, Ownership, Pin, Placement, Upload, User
from app.access import NotPermitted
from app.uploads import Uploads
from app.views.pins.attachments import AttachmentRow


class WebURL(Rule[URL]):
	name = "web_url"
	schemes = {"http", "https"}

	def check(self, value: URL):
		if value.scheme not in self.schemes:
			raise RuleError("must be an http:// or https:// URL")


class PinForm(Form):
	rules = Rules(
		{
			"url": [WebURL()],
			"attachment_ids": [Distinct()],
			"board_ids": [Distinct()],
		}
	)
	messages = {
		"url.invalid": "URL must be an http:// or https:// address.",
		"url.web_url": "URL must be an http:// or https:// address.",
	}

	title: str
	url: URL | None = None
	note: str = ""
	attachment_ids: list[UUID] = []
	attachment_names: list[str] = []
	file_names: list[str] = []
	board_ids: list[UUID] = []
	return_to: str | None = None

	def filenames(self, attachments: list[Attachment]) -> dict[UUID, str]:
		"""Return the filename of each kept attachment, by its ID.

		Raise `InvalidAttachments` when `attachment_ids` names an attachment
		outside `attachments` or does not pair with `attachment_names`.
		"""

		if len(self.attachment_ids) != len(self.attachment_names):
			raise InvalidAttachments()

		found = {}
		for attachment in attachments:
			found[attachment.id] = attachment
		filenames = {}
		for id, name in zip(self.attachment_ids, self.attachment_names):
			attachment = found.get(id)
			if attachment is None:
				raise InvalidAttachments()
			filenames[id] = attachment_filename(name, attachment.filename)
		return filenames

	def uploads(self, files: list[File]) -> list[Upload]:
		"""Return an upload for each of `files`, named by `file_names`.

		Raise `InvalidAttachments` when `file_names` does not pair with `files`.
		"""

		if len(self.file_names) != len(files):
			raise InvalidAttachments()

		uploads = []
		for name, file in zip(self.file_names, files):
			uploads.append(
				Upload(
					filename=attachment_filename(name, file.filename),
					content=file.content,
					content_type=file.content_type,
				)
			)
		return uploads


class InvalidAttachments(Exception):
	pass


def attachment_filename(name: str, filename: str) -> str:
	"""Return the filename that the typed `name` gives a file called `filename`.

	The result keeps the extension of `filename`. A blank `name` keeps
	`filename` as it is.
	"""

	name = name.strip()
	extension = PurePath(filename).suffix
	if not name:
		return filename
	elif name.endswith(extension):
		return name
	else:
		return name + extension


def _referring_board_id(
	context: Context,
	raw_url: str | None,
	placements: list[Placement],
) -> UUID | None:
	urls = context.get(URLs)

	match = urls.match(raw_url)
	if match is None or not match.named("boards.show"):
		return None
	for placement in placements:
		if placement.board_id == match.parameters["id"]:
			return placement.board_id
	return None


def _pin_return_url(
	context: Context,
	raw_url: str | None,
	pin: Pin,
	placements: list[Placement],
) -> URL:
	urls = context.get(URLs)

	match = urls.match(raw_url)
	if match is not None and match.named("pins.index"):
		return urls.route("pins.index")
	board_id = _referring_board_id(context, raw_url, placements)
	if board_id is None:
		return urls.route("pins.show", {"id": pin.id})
	return urls.route("boards.show", {"id": board_id})


def find_placeable_boards(context: Context) -> list[Board]:
	store = context.get(Store)
	auth = context.get(Authenticator[User])

	boards = Access(store, auth.user).find_boards()
	store.load(boards, "creator", "shares.user")
	return boards


def index(request: Request, context: Context) -> Response:
	store = context.get(Store)
	auth = context.get(Authenticator[User])
	views = context.get(Views)

	pins = Ownership(store, auth.user).find_pins()
	pins.sort(key=lambda pin: pin.created_at, reverse=True)
	store.load(pins, "links", "placements")

	return views.render(
		"pins/index",
		{
			"pins": pins,
		},
	)


def create(request: Request, context: Context) -> Response:
	store = context.get(Store)
	auth = context.get(Authenticator[User])
	submissions = context.get(Submissions)
	urls = context.get(URLs)

	form, errors = PinForm.validate(request.input)
	if "attachment_ids" in errors or "board_ids" in errors:
		return Response.text("400 Bad Request", status=Status.BAD_REQUEST)

	access = Access(store, auth.user)
	try:
		form.filenames([])
		uploads = form.uploads(request.files.all("files"))
		boards = [access.find_board(board_id) for board_id in form.board_ids]
	except InvalidAttachments, NotFoundError:
		return Response.text("400 Bad Request", status=Status.BAD_REQUEST)

	if errors:
		submissions.flash(errors, request.input)
		match = urls.match(form.return_to) if "return_to" not in errors else None
		if match is not None and match.named("boards.show"):
			query = {"board_id": str(match.parameters["id"])}
			return Response.redirect(urls.route("pins.new", query=query))
		else:
			return Response.redirect(urls.route("pins.new"))

	Pin.create(
		store,
		access,
		context.get(Uploads),
		title=form.title,
		urls=[form.url] if form.url is not None else [],
		note=form.note,
		uploads=uploads,
		boards=boards,
	)

	match = urls.match(form.return_to)
	if (
		match is not None
		and match.named("boards.show")
		and match.parameters["id"] in {board.id for board in boards}
	):
		return Response.redirect(urls.route("boards.show", match.parameters))
	else:
		return Response.redirect(urls.route("pins.index"))


def new(request: Request, context: Context) -> Response:
	store = context.get(Store)
	auth = context.get(Authenticator[User])
	views = context.get(Views)
	submission = context.get(Submission)
	urls = context.get(URLs)

	access = Access(store, auth.user)
	board_id = request.url.query.first("board_id")
	if board_id is not None:
		try:
			id = UUID(board_id)
		except ValueError:
			raise http.error.NotFoundError()
		board = access.find_board(id)
		selected_board_ids = [board.id]
		return_to = urls.route("boards.show", {"id": board.id})
	else:
		selected_board_ids = []
		return_to = urls.route("pins.index")

	return views.render(
		"pins/new",
		{
			"placeable_boards": find_placeable_boards(context),
			"selected_board_ids": set(
				submission.value("board_ids", selected_board_ids)
			),
			"return_to": return_to,
		},
	)


def show(request: Request, context: Context, id: UUID) -> Response:
	store = context.get(Store)
	auth = context.get(Authenticator[User])
	views = context.get(Views)

	access = Access(store, auth.user)
	pin = access.find_pin(id)
	store.load(pin, "creator", "links", "attachments", "placements")
	pin.attachments.sort(key=lambda attachment: (attachment.created_at, attachment.id))
	placements = pin.find_accessible_placements(store, access)
	store.load(placements, "board", "adder")
	adder = Placement.find_adder(
		placements,
		_referring_board_id(context, request.referrer, placements),
	)
	return views.render(
		"pins/show",
		{
			"access": access,
			"pin": pin,
			"accessible_boards": [placement.board for placement in placements],
			"adder": adder,
		},
	)


def edit(request: Request, context: Context, id: UUID) -> Response:
	store = context.get(Store)
	auth = context.get(Authenticator[User])
	views = context.get(Views)
	submission = context.get(Submission)

	access = Access(store, auth.user)
	pin = access.find_pin(id)
	if not pin.is_editable_by(access):
		raise NotPermitted(pin)
	store.load(pin, "links", "attachments")
	pin.attachments.sort(key=lambda attachment: (attachment.created_at, attachment.id))
	placements = pin.find_accessible_placements(store, access)
	selected_board_ids = [placement.board_id for placement in placements]

	found = {}
	for attachment in pin.attachments:
		found[str(attachment.id)] = attachment
	attachment_ids = submission.value(
		"attachment_ids",
		[attachment.id for attachment in pin.attachments],
	)
	attachment_names = submission.value(
		"attachment_names",
		[PurePath(attachment.filename).stem for attachment in pin.attachments],
	)
	attachment_rows = []
	for attachment_id, name in zip(attachment_ids, attachment_names):
		# A flashed attachment may have been removed since by another save.
		attachment = found.get(attachment_id)
		if attachment is not None:
			attachment_rows.append(AttachmentRow(attachment, name))

	return views.render(
		"pins/edit",
		{
			"pin": pin,
			"url": pin.links[0].url if pin.links else None,
			"attachment_rows": attachment_rows,
			"placeable_boards": find_placeable_boards(context),
			"selected_board_ids": set(
				submission.value("board_ids", selected_board_ids)
			),
			"return_to": _pin_return_url(
				context,
				request.referrer,
				pin,
				placements,
			),
		},
	)


def update(request: Request, context: Context, id: UUID) -> Response:
	store = context.get(Store)
	auth = context.get(Authenticator[User])
	submissions = context.get(Submissions)
	urls = context.get(URLs)

	access = Access(store, auth.user)
	pin = access.find_pin(id)

	form, errors = PinForm.validate(request.input)
	if "attachment_ids" in errors or "board_ids" in errors:
		return Response.text("400 Bad Request", status=Status.BAD_REQUEST)

	store.load(pin, "attachments")
	try:
		filenames = form.filenames(pin.attachments)
		uploads = form.uploads(request.files.all("files"))
		boards = [access.find_board(board_id) for board_id in form.board_ids]
	except InvalidAttachments, NotFoundError:
		return Response.text("400 Bad Request", status=Status.BAD_REQUEST)

	if errors:
		submissions.flash(errors, request.input)
		return Response.redirect(urls.route("pins.edit", {"id": pin.id}))

	return_to = _pin_return_url(
		context,
		form.return_to,
		pin,
		pin.find_accessible_placements(store, access),
	)
	pin.edit(
		store,
		access,
		context.get(Uploads),
		title=form.title,
		urls=[form.url] if form.url is not None else [],
		note=form.note,
		filenames=filenames,
		uploads=uploads,
		boards=boards,
	)

	return Response.redirect(return_to)


def delete(request: Request, context: Context, id: UUID) -> Response:
	store = context.get(Store)
	auth = context.get(Authenticator[User])
	urls = context.get(URLs)

	access = Access(store, auth.user)
	pin = access.find_pin(id)
	pin.delete(store, access)

	return Response.redirect(urls.route("pins.index"))
