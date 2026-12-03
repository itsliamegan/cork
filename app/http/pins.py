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

from app import Access, Attachment, Board, Ownership, Pin, Placement, User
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
	attachment_stems: list[str] = []
	file_stems: list[str] = []
	board_ids: list[UUID] = []
	return_to: str | None = None

	def stems(self, attachments: list[Attachment]) -> dict[UUID, str]:
		"""Return the stem of each kept attachment, by its ID.

		A blank stem keeps the attachment's own. Raise `InvalidAttachments` when
		`attachment_ids` names an attachment outside `attachments` or does not
		pair with `attachment_stems`.
		"""

		if len(self.attachment_ids) != len(self.attachment_stems):
			raise InvalidAttachments()

		existing = {attachment.id: attachment for attachment in attachments}
		stems = {}
		for id, typed in zip(self.attachment_ids, self.attachment_stems):
			attachment = existing.get(id)
			if attachment is None:
				raise InvalidAttachments()
			stem = typed.strip()
			if stem:
				stems[id] = stem
			else:
				stems[id] = attachment.filename.stem
		return stems

	def new_attachments(
		self,
		files: list[File],
	) -> list[tuple[Attachment.Filename, bytes, str]]:
		"""Return the filename, content, and content type of each of `files`.

		Each file takes its stem from `file_stems`, and a blank stem keeps the
		file's own. Raise `InvalidAttachments` when `file_stems` does not pair
		with `files`.
		"""

		if len(self.file_stems) != len(files):
			raise InvalidAttachments()

		new_attachments = []
		for typed, file in zip(self.file_stems, files):
			original = Attachment.Filename.parse(file.filename)
			stem = typed.strip()
			if stem:
				filename = original.with_stem(stem)
			else:
				filename = original
			new_attachments.append((filename, file.content, file.content_type))
		return new_attachments


class InvalidAttachments(Exception):
	pass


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
	uploads = context.get(Uploads)
	submissions = context.get(Submissions)
	urls = context.get(URLs)

	form, errors = PinForm.validate(request.input)
	if "attachment_ids" in errors or "board_ids" in errors:
		return Response.text("400 Bad Request", status=Status.BAD_REQUEST)

	access = Access(store, auth.user)
	try:
		form.stems([])
		new_attachments = form.new_attachments(request.files.all("files"))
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
		uploads,
		access,
		title=form.title,
		urls=[form.url] if form.url is not None else [],
		note=form.note,
		new_attachments=new_attachments,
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

	existing = {str(attachment.id): attachment for attachment in pin.attachments}
	attachment_ids = submission.value(
		"attachment_ids",
		[attachment.id for attachment in pin.attachments],
	)
	attachment_stems = submission.value(
		"attachment_stems",
		[attachment.filename.stem for attachment in pin.attachments],
	)
	attachment_rows = []
	for attachment_id, stem in zip(attachment_ids, attachment_stems):
		# A flashed attachment may have been removed since by another save.
		attachment = existing.get(attachment_id)
		if attachment is not None:
			attachment_rows.append(AttachmentRow(attachment, stem))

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
	uploads = context.get(Uploads)
	submissions = context.get(Submissions)
	urls = context.get(URLs)

	access = Access(store, auth.user)
	pin = access.find_pin(id)

	form, errors = PinForm.validate(request.input)
	if "attachment_ids" in errors or "board_ids" in errors:
		return Response.text("400 Bad Request", status=Status.BAD_REQUEST)

	store.load(pin, "attachments")
	try:
		stems = form.stems(pin.attachments)
		new_attachments = form.new_attachments(request.files.all("files"))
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
		uploads,
		access,
		title=form.title,
		urls=[form.url] if form.url is not None else [],
		note=form.note,
		stems=stems,
		new_attachments=new_attachments,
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
