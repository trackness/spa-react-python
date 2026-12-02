import urllib.request

from app.settings import get_settings


def main() -> None:
    url = f"http://127.0.0.1:{get_settings().port}/healthz"
    # A proxy variable in the container's environment must not send this loopback check through the proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=5) as response:
            healthy = response.status == 200
    except OSError:
        healthy = False
    raise SystemExit(0 if healthy else 1)


if __name__ == "__main__":
    main()
