import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).with_name(".env"), override=False)


def required_setting(name):
    value = os.environ.get(name)
    if not value or not value.strip():
        raise RuntimeError(f"Set {name} in the environment or in Solution/.env before starting Fyyur.")
    return value


database_url = required_setting("DATABASE_URL")
scheme, separator, address = database_url.partition("://")
if scheme in {"postgres", "postgresql"}:
    database_url = f"postgresql+psycopg{separator}{address}"

SQLALCHEMY_DATABASE_URI = database_url
SECRET_KEY = required_setting("SECRET_KEY")
