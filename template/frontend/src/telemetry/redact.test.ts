import { expect, test } from "vitest";
import { redactUrl } from "./redact";

test.each([
  [
    "/auth/callback?code=abc&state=xyz",
    "/auth/callback?code=REDACTED&state=REDACTED",
  ],
  ["/api/x?next=%2Fowners&code=abc", "/api/x?next=%2Fowners&code=REDACTED"],
  [
    "https://idp.test/t?session_state=s&id_token=i&access_token=a&refresh_token=r&client_secret=c",
    "https://idp.test/t?session_state=REDACTED&id_token=REDACTED&access_token=REDACTED&refresh_token=REDACTED&client_secret=REDACTED",
  ],
  ["/api/x?co%64e=abc", "/api/x?co%64e=REDACTED"],
  ["/api/x?codes=1&mode=dark", "/api/x?codes=1&mode=dark"],
  ["/api/x?%E0%A4%A=1", "/api/x?%E0%A4%A=1"],
  ["/healthz", "/healthz"],
])("%s becomes %s", (url, redacted) => {
  expect(redactUrl(url)).toBe(redacted);
});
