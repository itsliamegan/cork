from typing import TYPE_CHECKING
from uuid import UUID

from helios.database import Model, Store
from helios.url import URL

if TYPE_CHECKING:
	from app.pin import Pin


class Link(Model):
	table = "links"

	url: URL
	pin_id: UUID

	@classmethod
	def replace(cls, store: Store, pin: Pin, urls: list[URL]):
		store.load(pin, "links")
		kept: list[URL] = []
		for link in pin.links:
			if link.url in urls:
				kept.append(link.url)
			else:
				store.delete(link)

		for url in urls:
			if url not in kept:
				store.create(cls, url=url, pin_id=pin.id)
				kept.append(url)
