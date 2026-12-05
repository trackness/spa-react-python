// The same names and rule as the backend's app.logging.
export const SENSITIVE_QUERY_PARAMETERS: ReadonlySet<string> = new Set([
  "code",
  "state",
  "session_state",
  "id_token",
  "access_token",
  "refresh_token",
  "client_secret",
]);

function sensitive(key: string): boolean {
  try {
    return SENSITIVE_QUERY_PARAMETERS.has(
      decodeURIComponent(key.replaceAll("+", " ")),
    );
  } catch {
    return false; // app.logging's unquote_plus keeps a malformed escape, so it never matches either
  }
}

export function redactUrl(url: string): string {
  const start = url.indexOf("?") + 1;
  if (start === 0) return url;
  const query = url
    .slice(start)
    .split("&")
    .map((part) => {
      const separator = part.indexOf("=");
      return separator !== -1 && sensitive(part.slice(0, separator))
        ? `${part.slice(0, separator)}=REDACTED`
        : part;
    });
  return url.slice(0, start) + query.join("&");
}
