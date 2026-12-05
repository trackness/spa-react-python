import json
import sys
from collections.abc import Sequence
from pathlib import Path

from app.main import create_app


def main(argv: Sequence[str] | None = None) -> None:
    (path,) = sys.argv[1:] if argv is None else argv
    schema = json.dumps(create_app().openapi(), indent=2, ensure_ascii=False)
    Path(path).write_text(schema + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
