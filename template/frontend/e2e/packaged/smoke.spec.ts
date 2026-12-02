import { expect, test } from "@playwright/test";
import { projectName } from "../../src/project";

test("the packaged SPA shows the name, reaches the API and sends / with no-cache", async ({
  page,
}) => {
  const home = await page.goto("/");
  expect(home?.headers()["cache-control"]).toBe("no-cache");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(projectName);
  await expect(page.getByRole("status")).toHaveText("API connected");
});

test("a direct link to a nested route returns the SPA, also after a reload", async ({
  page,
}) => {
  const direct = await page.goto("/nested/route");
  expect(direct?.status()).toBe(200);
  expect(direct?.headers()["cache-control"]).toBe("no-cache");
  await expect(
    page.getByRole("heading", { name: "Page not found" }),
  ).toBeVisible();
  const reloaded = await page.reload();
  expect(reloaded?.status()).toBe(200);
  await expect(
    page.getByRole("heading", { name: "Page not found" }),
  ).toBeVisible();
});

test("an unknown API path keeps the API’s 404 for a browser navigation", async ({
  request,
}) => {
  const response = await request.get("/api/does-not-exist", {
    headers: { Accept: "text/html" },
  });
  expect(response.status()).toBe(404);
  expect(response.headers()["content-type"]).toBe("application/problem+json");
});

test("a missing asset is a 404 when requested as a browser loads scripts", async ({
  request,
}) => {
  const response = await request.get("/assets/does-not-exist.js", {
    headers: { Accept: "*/*" },
  });
  expect(response.status()).toBe(404);
  expect(response.headers()["content-type"]).toBe("application/problem+json");
});

test("/healthz answers JSON", async ({ request }) => {
  const response = await request.get("/healthz");
  expect(await response.json()).toEqual({ status: "ok" });
});

test("the API schema is served under /api/", async ({ request }) => {
  const response = await request.get("/api/openapi.json");
  expect(response.status()).toBe(200);
  const schema = (await response.json()) as { paths: Record<string, unknown> };
  expect(Object.keys(schema.paths)).toContain("/healthz");
});

test("/docs is the API documentation and loads the schema from /api/", async ({
  request,
}) => {
  const response = await request.get("/docs", {
    headers: { Accept: "text/html" },
  });
  expect(response.status()).toBe(200);
  expect(await response.text()).toContain("/api/openapi.json");
});
