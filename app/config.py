from datetime import timedelta
from pathlib import Path

import helios.app
import helios.assets.config
from helios.config import ConfigError, Environment
import helios.database.config
import helios.limit.config
import helios.session.config
import helios.session.driver.database
import helios.storage.driver.filesystem
import helios.storage.driver.s3
from helios.url import URL
import helios.view.config

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = Path(ROOT_DIR, ".env")
DATA_DIR = Path("/var/lib/cork")
BASE_URL = URL.parse("http://localhost:4000")


def application(environment: Environment) -> helios.app.Config:
	return helios.app.Config(
		base_url=environment.url("APP_BASE_URL", BASE_URL),
		# An upload holds about twice its size in memory while the request runs,
		# once in the worker and once in a temporary file on tmpfs. At this
		# limit, both workers saving at once stay within the server's memory.
		max_content_length=50_000_000,
	)


def views(environment: Environment) -> helios.view.config.Config:
	return helios.view.config.Config(
		environment.path("APP_VIEWS_DIR", Path(ROOT_DIR, "app", "views")),
	)


def assets(_environment: Environment) -> helios.assets.config.Config:
	return helios.assets.config.Config(
		directory=Path(ROOT_DIR, "app", "assets"),
		output=Path(ROOT_DIR, "public", "assets"),
		scripts=["main"],
		styles=["main"],
	)


def database(environment: Environment) -> helios.database.config.Config:
	return helios.database.config.Config(
		environment.path("APP_DATABASE_FILE", Path(DATA_DIR, "store.sqlite")),
		migrations=Path(ROOT_DIR, "database", "migrations"),
	)


def uploads(
	environment: Environment,
) -> helios.storage.driver.filesystem.Config | helios.storage.driver.s3.Config:
	match environment.text("APP_UPLOADS_DRIVER", "s3"):
		case "s3":
			return helios.storage.driver.s3.Config(
				endpoint=environment.url("APP_UPLOADS_ENDPOINT"),
				access_key_id=environment.require("APP_UPLOADS_ACCESS_KEY_ID"),
				secret_access_key=environment.require("APP_UPLOADS_SECRET_ACCESS_KEY"),
				bucket=environment.require("APP_UPLOADS_BUCKET"),
				timeout=timedelta(seconds=10),
				attempts=3,
			)
		case "directory":
			return helios.storage.driver.filesystem.Config(
				environment.path("APP_UPLOADS_DIR", Path(DATA_DIR, "uploads")),
			)
		case _:
			raise ConfigError(
				'configuration value APP_UPLOADS_DRIVER must be "s3" or "directory"'
			)


def session(environment: Environment) -> helios.session.config.Config:
	base_url = environment.url("APP_BASE_URL", BASE_URL)
	return helios.session.config.Config(
		helios.session.driver.database.Config(),
		secure=base_url.scheme == "https",
	)


def rate_limit(environment: Environment) -> helios.limit.config.Config:
	return helios.limit.config.Config(
		header=environment.text("APP_RATE_LIMIT_HEADER", "X-Forwarded-For"),
		limit=int(environment.text("APP_RATE_LIMIT_REQUESTS", "30")),
		window=timedelta(
			seconds=int(environment.text("APP_RATE_LIMIT_WINDOW_SECONDS", "300")),
		),
	)
