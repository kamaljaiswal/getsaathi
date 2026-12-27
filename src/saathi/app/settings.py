"""Every setting is read here and nowhere else, except the Sarvam key, which the Sarvam files read themselves."""
import hashlib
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
    whatsapp_token: str = ""     # all four, or WhatsApp stays off
    whatsapp_number: str = ""    # Meta's id of our number, not the number itself
    whatsapp_secret: str = ""
    whatsapp_verify: str = ""
    whatsapp_allowed: frozenset[str] = frozenset()   # only these may write or be written to; empty is nobody

    bill_flow: str = ""          # the Sarvam workflow that reads a bill; empty: bills are kept, not read
    bill_flow_environment: str = "test"
    report_agent: str = ""       # the Sarvam managed agent that writes the weekly report; empty: no reports
    code_template: str = ""      # Meta's authentication template; without it a code goes as plain text
    code_language: str = "en"
    voice_tool_key: str = ""     # what a voice agent shows to use our tools; empty: voice is off

    samvaad_key: str = ""        # for calls from the page: all five of these and the tool key, or no call button
    samvaad_org: str = ""
    samvaad_workspace: str = ""
    samvaad_app: str = ""
    samvaad_version: int | None = None

    @property
    def web_calls(self) -> bool:
        return all((self.voice_tool_key, self.samvaad_key, self.samvaad_org, self.samvaad_workspace, self.samvaad_app))

    @property
    def signin_key(self) -> str:
        """For the hashes of sign-in codes. Made from a secret we have, so there is no further one to keep."""
        return hashlib.sha256(f"signin:{self.app_password}".encode()).hexdigest()

    @property
    def whatsapp(self) -> bool:
        return all((self.whatsapp_token, self.whatsapp_number, self.whatsapp_secret, self.whatsapp_verify))


def _numbers(typed: str) -> frozenset[str]:
    """"+91 111..., 91222..." as Meta writes them: digits only. Anything too short or long is left out."""
    digits = ("".join(ch for ch in one if ch.isascii() and ch.isdigit()) for one in typed.split(","))
    return frozenset(d for d in digits if 8 <= len(d) <= 15)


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
        bill_flow=env("SARVAM_FLOW_ID", ""), bill_flow_environment=env("SARVAM_FLOW_ENVIRONMENT", "") or "test",
        report_agent=env("SARVAM_REPORT_AGENT_ID", ""),
        whatsapp_token=env("WHATSAPP_TOKEN", ""), whatsapp_number=env("WHATSAPP_PHONE_NUMBER_ID", ""),
        whatsapp_secret=env("META_APP_SECRET", ""), whatsapp_verify=env("WHATSAPP_VERIFY_TOKEN", ""),
        code_template=env("WHATSAPP_OTP_TEMPLATE", ""), code_language=env("WHATSAPP_OTP_LANGUAGE", "") or "en",
        voice_tool_key=env("VOICE_TOOL_KEY", ""),
        samvaad_key=env("SAMVAAD_API_KEY", ""), samvaad_org=env("SAMVAAD_ORG_ID", ""),
        samvaad_workspace=env("SAMVAAD_WORKSPACE_ID", ""), samvaad_app=env("SAMVAAD_APP_ID", ""),
        samvaad_version=int(env("SAMVAAD_APP_VERSION")) if (env("SAMVAAD_APP_VERSION") or "").isdigit() else None,
        whatsapp_allowed=_numbers(env("WHATSAPP_ALLOWED", "")),
    )
