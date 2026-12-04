"""Load only backend OpenAI settings from the ignored local .env file."""
import os
from pathlib import Path


def load_local_settings():
    path = Path(__file__).resolve().parents[1] / '.env'
    if not path.is_file():
        return
    allowed = {'OPENAI_API_KEY', 'OPENAI_AGENT_MODEL', 'OPENAI_DECISION_MODEL', 'OPENAI_REALTIME_MODEL'}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        name, separator, value = line.strip().partition('=')
        if separator and name in allowed:
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
                value = value[1:-1]
            os.environ.setdefault(name, value)
