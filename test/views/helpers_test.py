from helios.url import URL
from luna.test.assertion import assert_eq

from app.views.helpers import file_size, file_type, site


def test_site_shortens_to_hostname():
	url = URL.parse("https://plato.stanford.edu/entries/sartre/")

	shortened = site(url)

	assert_eq(shortened, "plato.stanford.edu")


def test_site_drops_www_prefix():
	url = URL.parse("https://www.example.com/articles")

	shortened = site(url)

	assert_eq(shortened, "example.com")


def test_site_falls_back_to_url_without_a_host():
	url = URL.parse("/entries/sartre")

	shortened = site(url)

	assert_eq(shortened, "/entries/sartre")


def test_file_type_names_the_extension_in_capitals():
	name = file_type("application/pdf")

	assert_eq(name, "PDF")


def test_file_type_uses_the_common_extension_for_jpeg():
	name = file_type("image/jpeg")

	assert_eq(name, "JPG")


def test_file_type_names_office_documents():
	name = file_type(
		"application/vnd.openxmlformats-officedocument.wordprocessingml.document"
	)

	assert_eq(name, "DOCX")


def test_file_type_falls_back_for_unknown_bytes():
	name = file_type("application/octet-stream")

	assert_eq(name, "File")


def test_file_type_falls_back_for_a_type_without_an_extension():
	name = file_type("application/x-cork-unregistered")

	assert_eq(name, "File")


def test_file_size_counts_bytes_below_a_kilobyte():
	size = file_size(999)

	assert_eq(size, "999 B")


def test_file_size_switches_to_kilobytes_at_one_thousand_bytes():
	size = file_size(1_000)

	assert_eq(size, "1 KB")


def test_file_size_rounds_kilobytes_to_whole_numbers():
	size = file_size(186_204)

	assert_eq(size, "186 KB")


def test_file_size_stays_in_kilobytes_below_a_rounded_megabyte():
	size = file_size(999_499)

	assert_eq(size, "999 KB")


def test_file_size_switches_to_megabytes_when_kilobytes_round_to_one_thousand():
	size = file_size(999_500)

	assert_eq(size, "1.0 MB")


def test_file_size_gives_megabytes_to_one_decimal_place():
	size = file_size(1_421_870)

	assert_eq(size, "1.4 MB")
