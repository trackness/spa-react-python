# SPA Template App

This application was created from the [spa-react-python](https://github.com/trackness/spa-react-python) template.

## Configuration

The backend reads its settings from environment variables when it starts. In development they can also go in `backend/.env`, and a variable set in the environment wins over the file. An invalid value, an empty one included, stops startup with an error naming the setting.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_PATH` | `data/app.db` | The SQLite file, relative to `backend/`; its directory is created if missing. |
| `HOST` | `127.0.0.1` | The address the server listens on. |
| `PORT` | `8000` | The port the server listens on. |
| `LOG_LEVEL` | `INFO` | The log level, applied to every logger. |
| `SHUTDOWN_DRAIN_TIMEOUT` | `10` | Seconds to wait for in-flight requests after a stop signal; see Shutdown budget. |
| `SHUTDOWN_CLEANUP_TIMEOUT` | `15` | Seconds allowed for application cleanup after in-flight requests drain; see Shutdown budget. |
| `FORWARDED_ALLOW_IPS` | `127.0.0.0/8,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7` | The proxies whose forwarded headers are trusted; see the Reverse proxy section. |

Each feature keeps its own prefixed settings, described in its own section.

### Shutdown budget

On a stop signal the server stops accepting requests and waits up to `SHUTDOWN_DRAIN_TIMEOUT` seconds for in-flight requests, then gives application cleanup up to `SHUTDOWN_CLEANUP_TIMEOUT` seconds, of which the last 5 are kept for flushing telemetry. The budget is their sum, 25 seconds by default; work still running when it is spent may be interrupted.

## Reverse proxy

Behind a reverse proxy, Uvicorn takes the client address and scheme from `X-Forwarded-For` and `X-Forwarded-Proto`, but only from sources listed in `FORWARDED_ALLOW_IPS`. The default trusts loopback (`127.0.0.0/8`, `::1`), the RFC 1918 networks (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) and IPv6 unique-local addresses (`fc00::/7`), which covers a proxy on the same host or Docker network.

Any caller in an allowed network can supply forwarded information, and so claim any client address or scheme. Narrow the list to the proxy's own addresses when other hosts share those networks.

Set `FORWARDED_ALLOW_IPS` in the environment or in `backend/.env` to override the default. The value replaces the whole default: a comma-separated list of addresses and CIDR ranges trusts only those, `*` trusts every source, and an empty value (`FORWARDED_ALLOW_IPS=`) trusts none.

A change takes effect only when the server starts, so restart the launcher (`task dev`, or `python -m app.launcher`) or recreate the container (`docker compose up -d`). Hot reload restarts application code, not server configuration.

## Licence

Choose the licence for your own work and add it as `LICENSE`. `THIRD-PARTY-NOTICES` carries the notices for source this application includes from others, starting with the template's MIT notice; keep it with the application.
