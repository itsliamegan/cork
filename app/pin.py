from typing import TYPE_CHECKING
from uuid import UUID

from helios.database import Model, Store, belongs_to, has_many
from helios.url import URL

from app.attachment import Attachment
from app.link import Link
from app.placement import Placement
from app.uploads import Uploads
from app.user import User

if TYPE_CHECKING:
	from app.access import Access
	from app.board import Board


class Pin(Model):
	table = "pins"

	title: str
	note: str = ""
	creator_id: UUID
	creator: User = belongs_to("creator_id")
	links: list[Link] = has_many("pin_id")
	attachments: list[Attachment] = has_many("pin_id")
	placements: list[Placement] = has_many("pin_id")

	@classmethod
	def create(
		cls,
		store: Store,
		access: Access,
		uploads: Uploads,
		title: str,
		urls: list[URL],
		note: str,
		new_attachments: list[tuple[Attachment.Filename, bytes, str]],
		boards: list[Board],
	) -> Pin:
		pin = store.create(
			cls,
			title=title,
			note=note,
			creator_id=access.user.id,
		)
		Link.replace(store, pin, urls)
		Attachment.replace(store, uploads, pin, {}, new_attachments)
		Placement.replace(store, pin, boards, access)
		return pin

	def edit(
		self,
		store: Store,
		access: Access,
		uploads: Uploads,
		title: str,
		urls: list[URL],
		note: str,
		stems: dict[UUID, str],
		new_attachments: list[tuple[Attachment.Filename, bytes, str]],
		boards: list[Board],
	):
		from app.access import NotPermitted

		if not self.is_editable_by(access):
			raise NotPermitted(self)

		Link.replace(store, self, urls)
		Attachment.replace(store, uploads, self, stems, new_attachments)
		Placement.replace(store, self, boards, access)
		store.update(self, title=title, note=note)

	def is_editable_by(self, access: Access) -> bool:
		return access.owns(self)

	def delete(self, store: Store, access: Access):
		from app.access import NotPermitted

		if not self.is_deletable_by(access):
			raise NotPermitted(self)

		store.delete(self)

	def is_deletable_by(self, access: Access) -> bool:
		return access.owns(self)

	def is_unfiled(self) -> bool:
		return not self.placements

	def find_accessible_placements(
		self,
		store: Store,
		access: Access,
	) -> list[Placement]:
		return (
			store.query(Placement)
			.where({"pin_id": self.id})
			.where_any(*access.board_conditions("board"))
			.all()
		)
