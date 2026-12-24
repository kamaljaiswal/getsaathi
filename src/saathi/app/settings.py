"""Every setting is read here and nowhere else, except the Sarvam key, which the Sarvam files read themselves."""
import os
from dataclasses import dataclass
from datetime import date
from urllib.parse import quote


@dataclass(frozen=True)
class Settings:
    owner_url: str               # makes the tables
    app_url: str                 # everything else; row-level security applies to it
    app_password: str
    fixed_today: date | None     # for tests
    has_sarvam_key: bool


def settings() -> Settings:
    env = os.environ.get
    host, name = env("DB_HOST", "127.0.0.1:5432"), env("DB_NAME", "postgres")
    owner, app = env("POSTGRES_PASSWORD", "local-only"), env("APP_DB_PASSWORD", "local-only")
    return Settings(
        owner_url=f"postgresql://postgres:{quote(owner, safe='')}@{host}/{name}",
        app_url=f"postgresql://saathi_app:{quote(app, safe='')}@{host}/{name}",
        app_password=app,
        fixed_today=date.fromisoformat(env("TODAY")) if env("TODAY") else None,
        has_sarvam_key=bool(env("SARVAM_API_KEY")),
    )
