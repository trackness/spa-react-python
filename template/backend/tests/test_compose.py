import re
from pathlib import Path

from app.settings import Settings

APP = Path(__file__).resolve().parents[2]


def test_the_default_shutdown_budget_is_below_the_stop_grace_period():
    compose = (APP / "compose.yaml").read_text(encoding="utf-8")
    (grace,) = re.findall(r"^    stop_grace_period: (\d+)s$", compose, re.MULTILINE)
    defaults = Settings()
    assert defaults.shutdown_drain_timeout + defaults.shutdown_cleanup_timeout < int(
        grace
    )
