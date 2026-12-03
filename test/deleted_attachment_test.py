from luna.test.assertion import assert_eq

from app import DeletedAttachment
from test.support import TestStore, TestUploads


def test_purge_deletes_the_files_and_records_of_attachments_deleted_before():
	with TestStore() as store, TestUploads() as uploads:
		due = store.create(DeletedAttachment, storage_key="sartre")
		uploads.put(due.storage_key, b"%PDF-1.7\n")
		kept = store.create(DeletedAttachment, storage_key="beauvoir")
		uploads.put(kept.storage_key, b"%PDF-1.7\n")

		DeletedAttachment.purge(store, uploads, kept.created_at)

		assert_eq(uploads.keys(), [kept.storage_key])
		assert_eq(
			[record.storage_key for record in store.find_all(DeletedAttachment)],
			[kept.storage_key],
		)
