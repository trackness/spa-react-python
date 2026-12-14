import { createMemoryHistory, RouterProvider } from "@tanstack/react-router";
import { afterEach, expect, test } from "vitest";
import { page } from "vitest/browser";
import { client } from "@/client/client.gen";
import { projectName } from "@/project";
import { createAppRouter } from "@/router";
import { renderWithQuery, testQueryClient } from "@/test/render";

afterEach(() => {
  client.setConfig({ fetch: undefined });
});

async function openHome() {
  const queryClient = testQueryClient();
  const router = createAppRouter(
    queryClient,
    createMemoryHistory({ initialEntries: ["/"] }),
  );
  await renderWithQuery(<RouterProvider router={router} />, queryClient);
}

test("shows the name and Connecting while /healthz is pending", async () => {
  client.setConfig({ fetch: () => new Promise<Response>(() => {}) });
  await openHome();
  await expect
    .element(page.getByRole("heading", { level: 1 }))
    .toHaveTextContent(projectName);
  await expect
    .element(page.getByRole("status"))
    .toHaveTextContent("Connecting to API…");
});

test("shows API connected once /healthz answers", async () => {
  await openHome();
  await expect
    .element(page.getByRole("status"))
    .toHaveTextContent("API connected");
});

test("shows the failure when the API cannot be reached", async () => {
  client.setConfig({
    fetch: () => Promise.reject(new TypeError("Failed to fetch")),
  });
  await openHome();
  await expect
    .element(page.getByRole("status"))
    .toHaveTextContent("Couldn’t reach the API");
});

test("the application's router restores scroll positions", () => {
  expect(createAppRouter(testQueryClient()).options.scrollRestoration).toBe(
    true,
  );
});
