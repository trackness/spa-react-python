import sys
from http.client import HTTPConnection

from app.settings import get_settings


def main() -> None:
    # Not urllib, which sends a loopback check through a proxy variable in the container.
    connection = HTTPConnection("127.0.0.1", get_settings().port, timeout=5)
    connection.request("GET", "/healthz")
    sys.exit(connection.getresponse().status != 200)


if __name__ == "__main__":
    main()
