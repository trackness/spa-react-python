import argparse
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from app.logging import configure_logging
from app.settings import get_settings


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.launcher")
    parser.add_argument(
        "--reload", action="store_true", help="restart on changes under app/"
    )
    args = parser.parse_args(argv)

    # An invalid setting stops the process here, before Uvicorn starts.
    settings = get_settings()
    configure_logging(settings.log_level)
    # The uvicorn command would need our logging setup as a separate config file.
    uvicorn.run(
        "app.main:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        timeout_graceful_shutdown=settings.shutdown_drain_timeout,
        log_config=None,
        # Uvicorn would read WEB_CONCURRENCY, and every worker would start its own scheduler.
        workers=1,
        # Without it, requests pipelined on one connection inherit the fields the one before bound.
        reset_contextvars=True,
        reload=args.reload,
        reload_dirs=[str(Path(__file__).parent)] if args.reload else None,
    )


if __name__ == "__main__":
    main()
