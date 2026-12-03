from luna.test.assertion import assert_eq, assert_raises

from app import Access, Attachment, DeletedAttachment, Pin, User
from app.access import NotPermitted
from test.support import TestStore, TestUploads


def test_deleting_an_attachment_records_its_storage_key():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = store.create(
			Attachment,
			storage_key="sartre",
			filename=Attachment.Filename.parse("Sartre.pdf"),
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
				filename=Attachment.Filename.parse(filename),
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


def test_attach_stores_each_files_content_under_its_storage_key():
	with TestStore() as store, TestUploads() as uploads:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		content = b"%PDF-1.7\n"

		Attachment.attach(
			store,
			uploads,
			Access(store, creator),
			pin,
			[
				(
					Attachment.Filename.parse("Being and Nothingness.pdf"),
					content,
					"application/pdf",
				),
			],
		)
		attachments = store.find_by(Attachment, pin_id=pin.id)

		assert_eq(len(attachments), 1)
		assert_eq(str(attachments[0].filename), "Being and Nothingness.pdf")
		assert_eq(attachments[0].content_type, "application/pdf")
		assert_eq(attachments[0].size, len(content))
		assert_eq(uploads.get(attachments[0].storage_key), content)


def test_attach_is_refused_to_a_user_who_cannot_edit_the_pin():
	with TestStore() as store, TestUploads() as uploads:
		creator = store.create(User, name="Creator")
		stranger = store.create(User, name="Stranger")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)

		with assert_raises(NotPermitted):
			Attachment.attach(
				store,
				uploads,
				Access(store, stranger),
				pin,
				[
					(
						Attachment.Filename.parse("Being and Nothingness.pdf"),
						b"%PDF-1.7\n",
						"application/pdf",
					),
				],
			)

		assert_eq(store.find_by(Attachment, pin_id=pin.id), [])


def test_retain_gives_a_kept_attachment_its_stem():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = store.create(
			Attachment,
			storage_key="sartre",
			filename=Attachment.Filename.parse("Sartre.pdf"),
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)

		Attachment.retain(
			store,
			Access(store, creator),
			pin,
			{attachment.id: "Being and Nothingness"},
		)

		assert_eq(
			str(store.find_one(Attachment, attachment.id).filename),
			"Being and Nothingness.pdf",
		)


def test_retain_deletes_an_attachment_left_out_of_stems():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Existentialism", creator_id=creator.id)
		kept = store.create(
			Attachment,
			storage_key="beauvoir",
			filename=Attachment.Filename.parse("Beauvoir.pdf"),
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)
		store.create(
			Attachment,
			storage_key="sartre",
			filename=Attachment.Filename.parse("Sartre.pdf"),
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)

		Attachment.retain(store, Access(store, creator), pin, {kept.id: "Beauvoir"})

		assert_eq(
			[attachment.id for attachment in store.find_by(Attachment, pin_id=pin.id)],
			[kept.id],
		)
		assert_eq(
			[deleted.storage_key for deleted in store.find_all(DeletedAttachment)],
			["sartre"],
		)


def test_retain_is_refused_to_a_user_who_cannot_edit_the_pin():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		stranger = store.create(User, name="Stranger")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = store.create(
			Attachment,
			storage_key="sartre",
			filename=Attachment.Filename.parse("Sartre.pdf"),
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)

		with assert_raises(NotPermitted):
			Attachment.retain(store, Access(store, stranger), pin, {})

		assert_eq(
			[stored.id for stored in store.find_by(Attachment, pin_id=pin.id)],
			[attachment.id],
		)


def test_stored_filename_keeps_a_slash_in_its_stem():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = store.create(
			Attachment,
			storage_key="sartre",
			filename=Attachment.Filename("Notes 1/2", ".pdf"),
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)

		stored = store.find_one(Attachment, attachment.id)

		assert_eq(stored.filename.stem, "Notes 1/2")
		assert_eq(stored.filename.extension, ".pdf")


def test_filename_splits_at_its_last_dot():
	filename = Attachment.Filename.parse("Seminar.tar.gz")

	assert_eq(filename.stem, "Seminar.tar")
	assert_eq(filename.extension, ".gz")


def test_filename_of_a_hidden_file_is_all_stem():
	filename = Attachment.Filename.parse(".reading-list")

	assert_eq(filename.stem, ".reading-list")
	assert_eq(filename.extension, "")


def test_filename_without_a_dot_has_no_extension():
	filename = Attachment.Filename.parse("Seminar outline")

	assert_eq(filename.stem, "Seminar outline")
	assert_eq(filename.extension, "")


def test_filename_with_stem_keeps_its_extension():
	filename = Attachment.Filename.parse("Sartre.pdf")

	assert_eq(
		str(filename.with_stem("Being and Nothingness")), "Being and Nothingness.pdf"
	)


def test_filename_with_stem_takes_a_stem_ending_with_the_extension_without_it():
	filename = Attachment.Filename.parse("Sartre.pdf")

	assert_eq(
		str(filename.with_stem("Being and Nothingness.pdf")),
		"Being and Nothingness.pdf",
	)


def test_filename_with_stem_takes_the_extension_in_another_case_without_it():
	filename = Attachment.Filename.parse("Sartre.pdf")

	assert_eq(
		str(filename.with_stem("Being and Nothingness.PDF")),
		"Being and Nothingness.pdf",
	)


def test_filename_with_stem_keeps_a_stem_shorter_than_the_extension():
	filename = Attachment.Filename.parse("Sartre.pdf")

	assert_eq(str(filename.with_stem("N")), "N.pdf")


def test_filename_without_an_extension_takes_a_stem_as_given():
	filename = Attachment.Filename.parse("outline")

	assert_eq(str(filename.with_stem("Seminar outline")), "Seminar outline")
