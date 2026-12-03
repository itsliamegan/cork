from uuid import uuid4

from luna.test.assertion import assert_eq

from app import Attachment, Pin, User
from app.uploads import Uploads
from test.support import TestApplication


def test_serves_a_pdf_for_the_browser_to_display():
	with TestApplication() as app:
		reader = app.store.create(User, name="Reader")
		pin = app.store.create(Pin, title="Sartre", creator_id=reader.id)
		content = b"%PDF-1.7\n"
		storage_key = str(uuid4())
		app.container.get(Uploads).put(storage_key, content)
		attachment = app.store.create(
			Attachment,
			storage_key=storage_key,
			filename=Attachment.Filename.parse("Being and Nothingness.pdf"),
			content_type="application/pdf",
			size=len(content),
			pin_id=pin.id,
		)
		app.sign_in(reader)

		res = app.client.get(f"/attachments/{attachment.id}")

		assert_eq(res.status_code, 200)
		assert_eq(res.data, content)
		assert_eq(res.headers["Content-Type"], "application/pdf")
		assert_eq(
			res.headers["Content-Disposition"],
			'inline; filename="Being and Nothingness.pdf"',
		)


def test_serves_an_html_file_as_a_download():
	with TestApplication() as app:
		reader = app.store.create(User, name="Reader")
		pin = app.store.create(Pin, title="Sartre", creator_id=reader.id)
		content = b"<!doctype html><script>alert(1)</script>\n"
		storage_key = str(uuid4())
		app.container.get(Uploads).put(storage_key, content)
		attachment = app.store.create(
			Attachment,
			storage_key=storage_key,
			filename=Attachment.Filename.parse("Reading list.html"),
			content_type="text/html",
			size=len(content),
			pin_id=pin.id,
		)
		app.sign_in(reader)

		res = app.client.get(f"/attachments/{attachment.id}")

		assert_eq(res.status_code, 200)
		assert_eq(
			res.headers["Content-Disposition"],
			'attachment; filename="Reading list.html"',
		)


def test_hides_an_attachment_on_a_pin_the_user_cannot_open():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		outsider = app.store.create(User, name="Outsider")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		content = b"%PDF-1.7\n"
		storage_key = str(uuid4())
		app.container.get(Uploads).put(storage_key, content)
		attachment = app.store.create(
			Attachment,
			storage_key=storage_key,
			filename=Attachment.Filename.parse("Being and Nothingness.pdf"),
			content_type="application/pdf",
			size=len(content),
			pin_id=pin.id,
		)
		app.sign_in(outsider)

		res = app.client.get(f"/attachments/{attachment.id}")

		assert_eq(res.status_code, 404)
