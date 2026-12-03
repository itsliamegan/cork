from html.parser import HTMLParser

from luna.test.assertion import assert_eq, assert_in, assert_not_in

from app import Archival, Attachment, Board, Pin, Placement, Recovery, Share, User
from test.support import TestApplication

REFERENCE_ATTRIBUTES = {
	"aria-controls",
	"aria-describedby",
	"aria-labelledby",
	"commandfor",
	"for",
	"form",
	"list",
	"popovertarget",
}


class References(HTMLParser):
	def __init__(self):
		super().__init__()
		self.ids: set[str] = set()
		self.references: list[tuple[str, str]] = []

	def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
		for name, value in attrs:
			if value is None:
				continue
			if name == "id":
				self.ids.add(value)
			elif name in REFERENCE_ATTRIBUTES:
				for id in value.split():
					self.references.append((name, id))


def test_every_page_reference_names_an_element_on_the_page():
	with TestApplication() as app:
		viewer = app.store.create(User, name="Viewer")
		participant = app.store.create(User, name="Participant")
		owned = app.store.create(Board, title="Reading", creator_id=viewer.id)
		shared = app.store.create(Board, title="Recipes", creator_id=participant.id)
		app.store.create(Share, board_id=owned.id, user_id=participant.id)
		app.store.create(Share, board_id=shared.id, user_id=viewer.id)
		own_pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=viewer.id,
		)
		other_pin = app.store.create(
			Pin,
			title="Soup",
			creator_id=participant.id,
		)
		own_placement = Placement.create(app.store, own_pin, owned, viewer)
		Placement.create(app.store, other_pin, owned, participant)
		shared_placement = Placement.create(app.store, other_pin, shared, participant)
		Archival.create(app.store, shared_placement, viewer)
		Recovery.create(app.store, viewer)
		app.sign_in(viewer)
		paths = [
			"/boards/",
			"/boards/new",
			f"/boards/{owned.id}",
			f"/boards/{owned.id}/edit",
			f"/boards/{shared.id}",
			"/pins/",
			"/pins/new",
			f"/pins/{own_pin.id}",
			f"/pins/{own_pin.id}/edit",
			f"/pins/{other_pin.id}",
			"/settings",
		]

		responses = [(path, app.client.get(path)) for path in paths]
		archive = app.client.post(
			"/archivals/",
			form={"placement_id": str(own_placement.id)},
			redirect=True,
		)
		responses.append(("/archivals/", archive))

		broken = []
		for path, res in responses:
			assert_eq(res.status_code, 200)
			page = References()
			page.feed(res.text)
			broken.extend(
				(path, name, id) for name, id in page.references if id not in page.ids
			)

		assert_eq(broken, [])


def test_pin_page_lists_each_attachment_with_its_type_and_size():
	with TestApplication() as app:
		reader = app.store.create(User, name="Reader")
		pin = app.store.create(Pin, title="Sartre", creator_id=reader.id)
		attachment = app.store.create(
			Attachment,
			storage_key="sartre",
			filename=Attachment.Filename.parse("Café de Flore.png"),
			content_type="image/png",
			size=1_421_870,
			pin_id=pin.id,
		)
		app.sign_in(reader)

		res = app.client.get(f"/pins/{pin.id}")

		assert_in(
			f'<a href="/attachments/{attachment.id}" data-turbo="false" target="_blank" rel="noopener noreferrer" class="pin-attachment-link">Café de Flore.png</a>',
			res.text,
		)
		assert_in("PNG · 1.4 MB", res.text)
		assert_not_in("No attachments.", res.text)


def test_pin_page_without_attachments_says_so():
	with TestApplication() as app:
		reader = app.store.create(User, name="Reader")
		pin = app.store.create(Pin, title="Sartre", creator_id=reader.id)
		app.sign_in(reader)

		res = app.client.get(f"/pins/{pin.id}")

		assert_in('<p class="frame-item frame-empty">No attachments.</p>', res.text)


def test_edit_pin_form_shows_each_attachments_stem():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		app.store.create(
			Attachment,
			storage_key="sartre",
			filename=Attachment.Filename.parse("Being and Nothingness.pdf"),
			content_type="application/pdf",
			size=186_204,
			pin_id=pin.id,
		)
		app.sign_in(creator)

		res = app.client.get(f"/pins/{pin.id}/edit")

		assert_in('value="Being and Nothingness"', res.text)
		assert_not_in('value="Being and Nothingness.pdf"', res.text)
