from luna.test.assertion import assert_eq

from app import Attachment, DeletedAttachment, Pin, User
from test.support import TestStore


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
