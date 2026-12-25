"""Local configuration: neither API credentials nor SEC contact travels via A2A."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    openai_key: str = ""
    model: str = "gpt-5-nano"
    sec_user_agent: str = ""
    detective_url: str = "http://127.0.0.1:9010/"
    resolver_url: str = "http://127.0.0.1:9011/"

    @classmethod
    def load(cls):
        load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
        return cls(
            openai_key=os.getenv("OPENAI_API_KEY", ""),
            model=os.getenv("OPENAI_MODEL", "gpt-5-nano"),
            sec_user_agent=os.getenv("SEC_USER_AGENT", ""),
            detective_url=os.getenv("DETECTIVE_AGENT_URL", "http://127.0.0.1:9010/"),
            resolver_url=os.getenv("RESOLVER_AGENT_URL", "http://127.0.0.1:9011/"),
        )
