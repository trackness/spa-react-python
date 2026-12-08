import { expect, test } from "@playwright/test";
import { projectName } from "../../src/project";

test("the packaged SPA shows the name and reaches the API", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(projectName);
  await expect(page.getByRole("status")).toHaveText("API connected");
});

test("a direct link to a nested route returns the SPA", async ({ page }) => {
  const direct = await page.goto("/nested/route");
  expect(direct?.status()).toBe(200);
  await expect(
    page.getByRole("heading", { name: "Page not found" }),
  ).toBeVisible();
});
