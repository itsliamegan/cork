from helios.url import URL
from luna.test.assertion import assert_eq

from app import Link, Pin, User
from test.support import TestStore, ids


def test_replace_keeps_the_link_of_a_resubmitted_url():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		kept = store.create(
			Link,
			url=URL.parse("https://plato.stanford.edu/entries/sartre/"),
			pin_id=pin.id,
		)

		Link.replace(
			store,
			pin,
			[URL.parse("https://plato.stanford.edu/entries/sartre/")],
		)

		assert_eq(ids(store.find_all(Link)), [kept.id])


def test_replace_swaps_the_link_of_a_changed_url():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		replaced = store.create(
			Link,
			url=URL.parse("https://plato.stanford.edu/entries/sartre/"),
			pin_id=pin.id,
		)

		Link.replace(
			store,
			pin,
			[URL.parse("https://plato.stanford.edu/entries/beauvoir/")],
		)
		links = store.find_all(Link)

		assert_eq(
			[link.url for link in links],
			[URL.parse("https://plato.stanford.edu/entries/beauvoir/")],
		)
		assert_eq([link.pin_id for link in links], [pin.id])
		assert_eq(store.find_by(Link, id=replaced.id), [])


def test_replace_with_no_urls_deletes_the_pins_links():
	with TestStore() as store:
		creator = store.create(User, name="Creator")
		pin = store.create(Pin, title="Sartre", creator_id=creator.id)
		store.create(
			Link,
			url=URL.parse("https://plato.stanford.edu/entries/sartre/"),
			pin_id=pin.id,
		)

		Link.replace(store, pin, [])

		assert_eq(store.find_all(Link), [])
