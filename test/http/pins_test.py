from io import BytesIO
from uuid import uuid4

from helios.http import Input
from helios.url import URL
from luna.test.assertion import assert_eq, assert_in, assert_not_in, assert_that

from app import Attachment, Board, Link, Pin, Placement, Share, User
from app.http.pins import PinForm
from app.uploads import Uploads
from test.support import TestApplication, checked_values


def test_creates_pin_with_placements_for_selected_boards():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		essays = app.store.create(Board, title="Essays", creator_id=creator.id)
		app.sign_in(creator)

		res = app.client.post(
			"/pins/",
			form={
				"title": "Stanford Entry on Sartre",
				"url": "https://plato.stanford.edu/entries/sartre/",
				"note": "Read the Negation section.",
				"board_ids": [str(essays.id), str(reading.id)],
				"return_to": f"/boards/{reading.id}",
			},
		)
		pin = app.store.find_all(Pin)[0]
		placements = app.store.find_by(Placement, pin_id=pin.id)

		assert_eq(res.status_code, 302)
		assert_eq(res.headers["Location"], f"/boards/{reading.id}")
		assert_eq(len(placements), 2)
		assert_eq(
			{placement.board_id for placement in placements}, {reading.id, essays.id}
		)
		assert_eq({placement.adder_id for placement in placements}, {creator.id})


def test_create_rejects_repeated_board_ids():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		app.sign_in(creator)

		res = app.client.post(
			"/pins/",
			form={
				"title": "Sartre",
				"url": "https://plato.stanford.edu/entries/sartre/",
				"board_ids": [str(reading.id), str(reading.id)],
			},
		)

		assert_eq(res.status_code, 400)
		assert_eq(app.store.find_all(Pin), [])


def test_create_from_board_with_missing_fields_returns_to_board_form():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		app.sign_in(creator)

		res = app.client.post(
			"/pins/",
			form={
				"title": "",
				"url": "https://plato.stanford.edu/entries/sartre/",
				"board_ids": [],
				"return_to": f"/boards/{reading.id}",
			},
		)

		assert_eq(res.status_code, 302)
		assert_eq(res.headers["Location"], f"/pins/new?board_id={reading.id}")
		assert_eq(app.store.find_all(Pin), [])


def test_edit_form_checks_accessible_placements():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		app.store.create(Board, title="Essays", creator_id=creator.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			note="Original note",
			creator_id=creator.id,
		)
		app.store.create(
			Placement, pin_id=pin.id, board_id=reading.id, adder_id=creator.id
		)
		app.sign_in(creator)

		res = app.client.get(f"/pins/{pin.id}/edit")

		assert_eq(res.status_code, 200)
		assert_in('value="Sartre"', res.text)
		assert_in(">Original note</textarea>", res.text)
		assert_eq(checked_values(res.text, "board_ids"), {str(reading.id)})


def test_new_form_from_board_lists_every_board():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		essays = app.store.create(Board, title="Essays", creator_id=creator.id)
		app.sign_in(creator)

		res = app.client.get(f"/pins/new?board_id={reading.id}")

		assert_eq(res.status_code, 200)
		assert_in(reading.title, res.text)
		assert_in(essays.title, res.text)


def test_new_form_rejects_inaccessible_boards():
	with TestApplication() as app:
		viewer = app.store.create(User, name="Viewer")
		stranger = app.store.create(User, name="Stranger")
		hidden = app.store.create(Board, title="Hidden", creator_id=stranger.id)
		app.sign_in(viewer)

		hidden_res = app.client.get(f"/pins/new?board_id={hidden.id}")
		malformed_res = app.client.get("/pins/new?board_id=not-a-board")

		assert_eq(hidden_res.status_code, 404)
		assert_eq(malformed_res.status_code, 404)


def test_edit_form_lists_every_board():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		essays = app.store.create(Board, title="Essays", creator_id=creator.id)
		unread = app.store.create(Board, title="Unread", creator_id=creator.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=creator.id,
		)
		for board in [reading, essays]:
			app.store.create(
				Placement, pin_id=pin.id, board_id=board.id, adder_id=creator.id
			)
		app.sign_in(creator)

		res = app.client.get(f"/pins/{pin.id}/edit")

		assert_eq(res.status_code, 200)
		for board in [reading, essays, unread]:
			assert_in(board.title, res.text)


def test_board_picker_includes_only_accessible_boards():
	with TestApplication() as app:
		viewer = app.store.create(User, name="Viewer")
		first_participant = app.store.create(User, name="First participant")
		second_participant = app.store.create(User, name="Second participant")
		incoming_creator = app.store.create(User, name="Incoming creator")
		incoming_participant = app.store.create(User, name="Incoming participant")
		hidden_creator = app.store.create(User, name="Hidden creator")
		private = app.store.create(Board, title="Private notes", creator_id=viewer.id)
		shared = app.store.create(Board, title="Shared reading", creator_id=viewer.id)
		incoming = app.store.create(
			Board, title="Incoming", creator_id=incoming_creator.id
		)
		hidden = app.store.create(Board, title="Hidden", creator_id=hidden_creator.id)
		for board, user in [
			(shared, first_participant),
			(shared, second_participant),
			(incoming, viewer),
			(incoming, incoming_participant),
			(hidden, incoming_participant),
		]:
			app.store.create(Share, board_id=board.id, user_id=user.id)
		app.sign_in(viewer)

		res = app.client.get(f"/pins/new?board_id={private.id}")

		assert_eq(res.status_code, 200)
		for board in [private, shared, incoming]:
			assert_in(board.title, res.text)
		assert_not_in(hidden.title, res.text)


def test_update_changes_pin_and_its_boards():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		essays = app.store.create(Board, title="Essays", creator_id=creator.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=creator.id,
		)
		app.store.create(
			Link,
			url=URL.parse("https://plato.stanford.edu/entries/sartre/"),
			pin_id=pin.id,
		)
		app.store.create(
			Placement, pin_id=pin.id, board_id=reading.id, adder_id=creator.id
		)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={
				"_method": "PUT",
				"title": "Updated Sartre",
				"url": "https://example.com/updated",
				"note": "Updated note",
				"board_ids": [str(essays.id)],
			},
		)
		stored = app.store.find_one(Pin, pin.id)
		app.store.load(stored, "links")
		placements = app.store.find_by(Placement, pin_id=pin.id)

		assert_eq(res.status_code, 302)
		assert_eq((stored.title, stored.note), ("Updated Sartre", "Updated note"))
		assert_eq(
			[link.url for link in stored.links],
			[URL.parse("https://example.com/updated")],
		)
		assert_eq([placement.board_id for placement in placements], [essays.id])


def test_invalid_board_selections_do_not_partially_mutate_pins():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		stranger = app.store.create(User, name="Stranger")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		private = app.store.create(Board, title="Private", creator_id=stranger.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=creator.id,
		)
		placement = app.store.create(
			Placement, pin_id=pin.id, board_id=reading.id, adder_id=creator.id
		)
		app.sign_in(creator)

		for board_ids in [[str(uuid4())], [str(private.id)]]:
			res = app.client.post(
				"/pins/",
				form={
					"title": "New pin",
					"url": "https://new.example",
					"board_ids": board_ids,
				},
			)
			assert_eq(res.status_code, 400)
			assert_eq(
				[stored_pin.id for stored_pin in app.store.find_all(Pin)], [pin.id]
			)

			res = app.client.post(
				f"/pins/{pin.id}",
				form={
					"_method": "PUT",
					"title": "Changed",
					"url": "https://changed.example",
					"board_ids": board_ids,
				},
			)
			assert_eq(res.status_code, 400)
			assert_eq(app.store.find_one(Pin, pin.id).title, "Sartre")
			assert_eq(app.store.find_one(Placement, placement.id).board_id, reading.id)


def test_unrelated_user_cannot_open_pin_details():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		stranger = app.store.create(User, name="Stranger")
		board = app.store.create(Board, title="Reading", creator_id=creator.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=creator.id,
		)
		app.store.create(
			Placement, pin_id=pin.id, board_id=board.id, adder_id=creator.id
		)
		app.sign_in(stranger)

		assert_eq(app.client.get(f"/pins/{pin.id}").status_code, 404)


def test_pin_details_embed_frame_with_accessible_boards_and_actions():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		participant = app.store.create(User, name="Participant")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		shared = app.store.create(Board, title="Shared", creator_id=creator.id)
		app.store.create(Share, board_id=shared.id, user_id=participant.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			note="Read this closely.",
			creator_id=creator.id,
		)
		app.store.create(
			Link,
			url=URL.parse("https://plato.stanford.edu/entries/sartre/"),
			pin_id=pin.id,
		)
		app.store.create(
			Placement, pin_id=pin.id, board_id=reading.id, adder_id=creator.id
		)
		app.store.create(
			Placement, pin_id=pin.id, board_id=shared.id, adder_id=participant.id
		)
		app.sign_in(participant)

		res = app.client.get(f"/pins/{pin.id}")

		assert_in("https://plato.stanford.edu/entries/sartre/", res.text)


def test_pin_details_use_referring_board_placement():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		participant = app.store.create(User, name="Participant")
		reading = app.store.create(Board, title="Reading", creator_id=creator.id)
		essays = app.store.create(Board, title="Essays", creator_id=creator.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=creator.id,
		)
		app.store.create(
			Placement, pin_id=pin.id, board_id=reading.id, adder_id=creator.id
		)
		app.store.create(
			Placement, pin_id=pin.id, board_id=essays.id, adder_id=participant.id
		)
		app.sign_in(creator)

		res = app.client.get(
			f"/pins/{pin.id}", headers={"Referer": f"/boards/{essays.id}"}
		)

		assert_eq(res.status_code, 200)
		assert_in("Participant", res.text)


def test_owned_pins_index_includes_unfiled_pins_and_hides_other_creators():
	with TestApplication() as app:
		viewer = app.store.create(User, name="Viewer")
		other_creator = app.store.create(User, name="Other creator")
		shared = app.store.create(
			Board, title="Shared reading", creator_id=other_creator.id
		)
		app.store.create(Share, board_id=shared.id, user_id=viewer.id)
		owned = app.store.create(
			Pin,
			title="Owned unfiled",
			creator_id=viewer.id,
		)
		visible = app.store.create(
			Pin,
			title="Someone else's pin",
			creator_id=other_creator.id,
		)
		app.store.create(
			Placement, pin_id=visible.id, board_id=shared.id, adder_id=other_creator.id
		)
		app.sign_in(viewer)

		res = app.client.get("/pins/")

		assert_eq(res.status_code, 200)
		assert_in(owned.title, res.text)
		assert_not_in(visible.title, res.text)


def test_pins_index_lists_every_pin_without_board_titles():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		board = app.store.create(
			Board, title="Board title must not be displayed", creator_id=creator.id
		)
		first = app.store.create(
			Pin,
			title="First pin",
			creator_id=creator.id,
		)
		second = app.store.create(
			Pin,
			title="Second pin",
			creator_id=creator.id,
		)
		app.store.create(
			Placement, pin_id=first.id, board_id=board.id, adder_id=creator.id
		)
		app.sign_in(creator)

		res = app.client.get("/pins/")

		assert_eq(res.status_code, 200)
		assert_in(first.title, res.text)
		assert_in(second.title, res.text)
		assert_not_in(board.title, res.text)


def test_new_form_and_creation_allow_no_board():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		app.store.create(Board, title="Reading", creator_id=creator.id)
		app.sign_in(creator)

		form_res = app.client.get("/pins/new")
		create_res = app.client.post(
			"/pins/",
			form={"title": "Unfiled", "url": "https://example.com"},
		)
		pin = app.store.find_by(Pin, title="Unfiled")[0]

		assert_eq(form_res.status_code, 200)
		assert_eq(create_res.headers["Location"], "/pins/")
		assert_eq(app.store.find_by(Placement, pin_id=pin.id), [])


def test_pin_form_accepts_http_and_https_urls():
	for url in [
		"http://example.com",
		"https://example.com/a/b?c=d#e",
		"HTTPS://Example.com:8080/",
		"http://[::1]/",
	]:
		_, errors = PinForm.validate(Input({"title": "Sartre", "url": url}))

		assert_that(not errors)


def test_pin_form_rejects_urls_that_are_malformed_or_not_http():
	for url in [
		"example.com",
		"/entries/sartre",
		"https://",
		"http://exa mple.com",
		"http://example.com:port",
		"http://[::1",
		"ftp://example.com",
		"javascript:alert(1)",
		"mailto:someone@example.com",
		"file:///etc/passwd",
	]:
		_, errors = PinForm.validate(Input({"title": "Sartre", "url": url}))

		assert_in("url", errors)


def test_create_keeps_the_fragment_of_a_url():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		app.sign_in(creator)

		app.client.post(
			"/pins/",
			form={
				"title": "Sartre",
				"url": "https://plato.stanford.edu/entries/sartre/?a=b#negation",
			},
		)
		pin = app.store.find_all(Pin)[0]
		app.store.load(pin, "links")

		assert_eq(
			[link.url for link in pin.links],
			[URL.parse("https://plato.stanford.edu/entries/sartre/?a=b#negation")],
		)


def test_create_rejects_invalid_url():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		app.sign_in(creator)

		res = app.client.post(
			"/pins/",
			form={"title": "Sartre", "url": "javascript:alert(1)"},
		)

		assert_eq(res.status_code, 302)
		assert_eq(res.headers["Location"], "/pins/new")
		assert_eq(app.store.find_all(Pin), [])


def test_creates_pin_without_url_from_blank_field():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		app.sign_in(creator)

		res = app.client.post("/pins/", form={"title": "Sartre", "url": ""})
		pin = app.store.find_by(Pin, title="Sartre")[0]
		app.store.load(pin, "links")

		assert_eq(res.status_code, 302)
		assert_eq([link.url for link in pin.links], [])


def test_update_clears_url_from_blank_field():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=creator.id,
		)
		app.store.create(Link, url=URL.parse("https://sartre.example"), pin_id=pin.id)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={"_method": "PUT", "title": "Sartre", "url": ""},
		)
		stored = app.store.find_one(Pin, pin.id)
		app.store.load(stored, "links")

		assert_eq(res.status_code, 302)
		assert_eq([link.url for link in stored.links], [])


def test_pages_render_a_pin_without_url():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		board = app.store.create(Board, title="Reading", creator_id=creator.id)
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		app.store.create(
			Placement, pin_id=pin.id, board_id=board.id, adder_id=creator.id
		)
		app.sign_in(creator)

		index_res = app.client.get("/pins/")
		show_res = app.client.get(f"/pins/{pin.id}")
		edit_res = app.client.get(f"/pins/{pin.id}/edit")
		board_res = app.client.get(f"/boards/{board.id}")

		assert_eq(index_res.status_code, 200)
		assert_eq(show_res.status_code, 200)
		assert_eq(edit_res.status_code, 200)
		assert_eq(board_res.status_code, 200)


def test_owned_unfiled_pin_is_accessible_only_to_creator():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		stranger = app.store.create(User, name="Stranger")
		pin = app.store.create(
			Pin,
			title="Unfiled",
			creator_id=creator.id,
		)

		app.sign_in(creator)
		creator_res = app.client.get(f"/pins/{pin.id}")
		assert_eq(creator_res.status_code, 200)
		app.sign_in(stranger)
		assert_eq(app.client.get(f"/pins/{pin.id}").status_code, 404)


def test_owned_pin_hides_inaccessible_board_names():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		hidden_creator = app.store.create(User, name="Hidden creator")
		hidden = app.store.create(
			Board, title="Secret plans", creator_id=hidden_creator.id
		)
		pin = app.store.create(
			Pin,
			title="Owned pin",
			creator_id=creator.id,
		)
		app.store.create(
			Placement, pin_id=pin.id, board_id=hidden.id, adder_id=hidden_creator.id
		)
		app.sign_in(creator)

		index_res = app.client.get("/pins/")
		show_res = app.client.get(f"/pins/{pin.id}")
		edit_res = app.client.get(f"/pins/{pin.id}/edit")

		assert_eq(index_res.status_code, 200)
		assert_not_in(hidden.title, index_res.text)
		for res in [show_res, edit_res]:
			assert_eq(res.status_code, 200)
			assert_not_in(hidden.title, res.text)


def test_deletes_pin():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(
			Pin,
			title="Unfiled",
			creator_id=creator.id,
		)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={"_method": "DELETE"},
		)

		assert_eq(res.status_code, 302)
		assert_eq(res.headers["Location"], "/pins/")
		assert_eq(app.store.find_all(Pin), [])


def test_edit_form_is_refused_to_participants_and_hidden_from_strangers():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		participant = app.store.create(User, name="Participant")
		stranger = app.store.create(User, name="Stranger")
		board = app.store.create(Board, title="Reading", creator_id=creator.id)
		app.store.create(Share, board_id=board.id, user_id=participant.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=creator.id,
		)
		Placement.create(app.store, pin, board, creator)

		app.sign_in(participant)
		participant_res = app.client.get(f"/pins/{pin.id}/edit")
		app.sign_in(stranger)
		stranger_res = app.client.get(f"/pins/{pin.id}/edit")

		assert_eq(participant_res.status_code, 403)
		assert_eq(stranger_res.status_code, 404)


def test_update_is_refused_to_participants_and_hidden_from_strangers():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		participant = app.store.create(User, name="Participant")
		stranger = app.store.create(User, name="Stranger")
		board = app.store.create(Board, title="Reading", creator_id=creator.id)
		app.store.create(Share, board_id=board.id, user_id=participant.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=creator.id,
		)
		app.store.create(Link, url=URL.parse("https://sartre.example"), pin_id=pin.id)
		Placement.create(app.store, pin, board, creator)
		form = {
			"_method": "PUT",
			"title": "Beauvoir",
			"url": "https://beauvoir.example",
			"note": "Read next",
			"board_ids": [],
		}

		app.sign_in(participant)
		participant_res = app.client.post(f"/pins/{pin.id}", form=form)
		app.sign_in(stranger)
		stranger_res = app.client.post(f"/pins/{pin.id}", form=form)
		stored = app.store.find_one(Pin, pin.id)
		app.store.load(stored, "links", "placements")

		assert_eq(participant_res.status_code, 403)
		assert_eq(stranger_res.status_code, 404)
		assert_eq(stored.title, "Sartre")
		assert_eq(
			[link.url for link in stored.links],
			[URL.parse("https://sartre.example")],
		)
		assert_eq(stored.note, "")
		assert_eq(
			[placement.board_id for placement in stored.placements],
			[board.id],
		)


def test_delete_is_refused_to_participants_and_hidden_from_strangers():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		participant = app.store.create(User, name="Participant")
		stranger = app.store.create(User, name="Stranger")
		board = app.store.create(Board, title="Reading", creator_id=creator.id)
		app.store.create(Share, board_id=board.id, user_id=participant.id)
		pin = app.store.create(
			Pin,
			title="Sartre",
			creator_id=creator.id,
		)
		Placement.create(app.store, pin, board, creator)
		form = {"_method": "DELETE"}

		app.sign_in(participant)
		participant_res = app.client.post(f"/pins/{pin.id}", form=form)
		app.sign_in(stranger)
		stranger_res = app.client.post(f"/pins/{pin.id}", form=form)

		assert_eq(participant_res.status_code, 403)
		assert_eq(stranger_res.status_code, 404)
		assert_eq([stored.id for stored in app.store.find_all(Pin)], [pin.id])


def test_create_attaches_each_file_under_its_typed_name():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		app.sign_in(creator)
		content = b"%PDF-1.7\n"

		res = app.client.post(
			"/pins/",
			form={
				"title": "Sartre",
				"file_names": ["Being and Nothingness"],
				"files": [(BytesIO(content), "scan-0042.pdf")],
			},
		)
		pin = app.store.find_all(Pin)[0]
		attachments = app.store.find_by(Attachment, pin_id=pin.id)

		assert_eq(res.status_code, 302)
		assert_eq(len(attachments), 1)
		assert_eq(attachments[0].filename, "Being and Nothingness.pdf")
		assert_eq(attachments[0].content_type, "application/pdf")
		assert_eq(app.container.get(Uploads).get(attachments[0].storage_key), content)


def test_create_rejects_file_names_that_do_not_pair_with_files():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		app.sign_in(creator)

		res = app.client.post(
			"/pins/",
			form={
				"title": "Sartre",
				"file_names": ["Being and Nothingness", "Nausea"],
				"files": [(BytesIO(b"%PDF-1.7\n"), "scan-0042.pdf")],
			},
		)

		assert_eq(res.status_code, 400)
		assert_eq(app.store.find_all(Pin), [])


def test_create_rejects_an_existing_attachment():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = app.store.create(
			Attachment,
			storage_key="sartre",
			filename="Sartre.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)
		app.sign_in(creator)

		res = app.client.post(
			"/pins/",
			form={
				"title": "Beauvoir",
				"attachment_ids": [str(attachment.id)],
				"attachment_names": ["Sartre"],
			},
		)

		assert_eq(res.status_code, 400)
		assert_eq(app.store.find_by(Pin, title="Beauvoir"), [])


def test_update_renames_an_attachment_and_keeps_its_extension():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = app.store.create(
			Attachment,
			storage_key="sartre",
			filename="Sartre.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={
				"_method": "PUT",
				"title": "Sartre",
				"attachment_ids": [str(attachment.id)],
				"attachment_names": ["Being and Nothingness"],
			},
		)

		assert_eq(res.status_code, 302)
		assert_eq(
			app.store.find_one(Attachment, attachment.id).filename,
			"Being and Nothingness.pdf",
		)


def test_update_keeps_a_typed_name_that_ends_with_the_extension():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = app.store.create(
			Attachment,
			storage_key="sartre",
			filename="Sartre.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={
				"_method": "PUT",
				"title": "Sartre",
				"attachment_ids": [str(attachment.id)],
				"attachment_names": ["Being and Nothingness.pdf"],
			},
		)

		assert_eq(res.status_code, 302)
		assert_eq(
			app.store.find_one(Attachment, attachment.id).filename,
			"Being and Nothingness.pdf",
		)


def test_update_names_a_file_without_an_extension_as_typed():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={
				"_method": "PUT",
				"title": "Sartre",
				"file_names": ["Seminar outline"],
				"files": [(BytesIO(b"Nausea, chapter one\n"), "outline")],
			},
		)
		attachments = app.store.find_by(Attachment, pin_id=pin.id)

		assert_eq(res.status_code, 302)
		assert_eq(
			[attachment.filename for attachment in attachments], ["Seminar outline"]
		)


def test_update_deletes_an_attachment_left_out_of_the_form():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		app.store.create(
			Attachment,
			storage_key="sartre",
			filename="Sartre.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={"_method": "PUT", "title": "Sartre"},
		)

		assert_eq(res.status_code, 302)
		assert_eq(app.store.find_by(Attachment, pin_id=pin.id), [])


def test_update_rejects_attachment_names_that_do_not_pair_with_ids():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = app.store.create(
			Attachment,
			storage_key="sartre",
			filename="Sartre.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={
				"_method": "PUT",
				"title": "Sartre",
				"attachment_ids": [str(attachment.id)],
				"attachment_names": [],
			},
		)

		assert_eq(res.status_code, 400)
		assert_eq(
			[stored.id for stored in app.store.find_by(Attachment, pin_id=pin.id)],
			[attachment.id],
		)


def test_update_rejects_an_attachment_of_another_pin():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		other = app.store.create(Pin, title="Beauvoir", creator_id=creator.id)
		elsewhere = app.store.create(
			Attachment,
			storage_key="beauvoir",
			filename="Beauvoir.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=other.id,
		)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={
				"_method": "PUT",
				"title": "Sartre",
				"attachment_ids": [str(elsewhere.id)],
				"attachment_names": ["Beauvoir"],
			},
		)

		assert_eq(res.status_code, 400)
		assert_eq(app.store.find_one(Attachment, elsewhere.id).pin_id, other.id)


def test_update_rejects_a_repeated_attachment():
	with TestApplication() as app:
		creator = app.store.create(User, name="Creator")
		pin = app.store.create(Pin, title="Sartre", creator_id=creator.id)
		attachment = app.store.create(
			Attachment,
			storage_key="sartre",
			filename="Sartre.pdf",
			content_type="application/pdf",
			size=1024,
			pin_id=pin.id,
		)
		app.sign_in(creator)

		res = app.client.post(
			f"/pins/{pin.id}",
			form={
				"_method": "PUT",
				"title": "Sartre",
				"attachment_ids": [str(attachment.id), str(attachment.id)],
				"attachment_names": ["Sartre", "Nausea"],
			},
		)

		assert_eq(res.status_code, 400)


def test_pin_form_keeps_the_filename_for_a_blank_name():
	attachment = Attachment(
		storage_key="sartre",
		filename="Sartre.pdf",
		content_type="application/pdf",
		size=1024,
		pin_id=uuid4(),
	)
	form, _ = PinForm.validate(
		Input(
			{
				"title": "Sartre",
				"attachment_ids": [str(attachment.id)],
				"attachment_names": ["  "],
			}
		)
	)

	filenames = form.filenames([attachment])

	assert_eq(filenames, {attachment.id: "Sartre.pdf"})
