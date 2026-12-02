from pathlib import Path

import structlog
from alembic import command
from alembic.config import Config

from app import launcher
from app.logging import configure_logging
from app.settings import get_settings

PYPROJECT = Path("pyproject.toml")

logger = structlog.get_logger(__name__)


def main(pyproject: Path = PYPROJECT) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    try:
        command.upgrade(Config(toml_file=pyproject), "head")
    except Exception:
        logger.exception("startup migration failed")
        raise SystemExit(1) from None
    launcher.main([])


if __name__ == "__main__":
    main()
