from luna.test.assertion import assert_eq

from app import Attachment, DeletedAttachment, Pin, Upload, User
from test.support import TestStore, TestUploads


def test_deleting_an_attachment_records_its_storage_key():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = store.create(
			Attachment,
			storage_key="sartre",
			filename="Sartre.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)

		store.delete(attachment)

		assert_eq(
			[deleted.storage_key for deleted in store.find_all(DeletedAttachment)],
			["sartre"],
		)


def test_deleting_a_pin_records_the_storage_key_of_each_attachment():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Existentialism", creator_id=creator.id)
		for storage_key, filename in [
			("sartre", "Sartre.pdf"),
			("beauvoir", "Beauvoir.pdf"),
		]:
			store.create(
				Attachment,
				storage_key=storage_key,
				filename=filename,
				content_type="application/pdf",
				size=1024,
				pin_id=pin.id,
			)

		store.delete(pin)

		assert_eq(
			sorted(
				deleted.storage_key for deleted in store.find_all(DeletedAttachment)
			),
			["beauvoir", "sartre"],
		)


def test_replace_stores_an_uploads_content_under_its_storage_key():
	with TestStore() as store, TestUploads() as bucket:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		upload = Upload(
			filename="Being and Nothingness.pdf",
			content=b"%PDF-1.7\n",
			content_type="application/pdf",
		)

		Attachment.replace(store, bucket, pin, {}, [upload])
		attachments = store.find_by(Attachment, pin_id=pin.id)

		assert_eq(len(attachments), 1)
		assert_eq(attachments[0].filename, "Being and Nothingness.pdf")
		assert_eq(attachments[0].content_type, "application/pdf")
		assert_eq(attachments[0].size, len(upload.content))
		assert_eq(bucket.get(attachments[0].storage_key), upload.content)


def test_replace_renames_a_kept_attachment():
	with TestStore() as store, TestUploads() as bucket:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = store.create(
			Attachment,
			storage_key="sartre",
			filename="Sartre.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)

		Attachment.replace(
			store,
			bucket,
			pin,
			{attachment.id: "Being and Nothingness.pdf"},
			[],
		)

		assert_eq(
			store.find_one(Attachment, attachment.id).filename,
			"Being and Nothingness.pdf",
		)


def test_replace_deletes_an_attachment_left_out_of_filenames():
	with TestStore() as store, TestUploads() as bucket:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Existentialism", creator_id=creator.id)
		kept = store.create(
			Attachment,
			storage_key="beauvoir",
			filename="Beauvoir.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)
		store.create(
			Attachment,
			storage_key="sartre",
			filename="Sartre.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)

		Attachment.replace(store, bucket, pin, {kept.id: "Beauvoir.pdf"}, [])

		assert_eq(
			[attachment.id for attachment in store.find_by(Attachment, pin_id=pin.id)],
			[kept.id],
		)
		assert_eq(
			[deleted.storage_key for deleted in store.find_all(DeletedAttachment)],
			["sartre"],
		)
