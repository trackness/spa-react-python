import { afterEach, expect, test, vi } from "vitest";
import { page } from "vitest/browser";
import { client } from "@/client/client.gen";
import { PetsForm } from "@/test/pets-form";
import { renderWithQuery } from "@/test/render";

afterEach(() => {
  client.setConfig({ fetch: undefined });
});

function respondWith(errors: { detail: string; pointer: string }[]) {
  const fetch = vi.fn(() =>
    Promise.resolve(
      Response.json(
        {
          type: "about:blank",
          title: "Unprocessable Content",
          status: 422,
          detail: "Request validation failed.",
          errors: errors.map((error) => ({ ...error, location: "body" })),
        },
        {
          status: 422,
          headers: { "Content-Type": "application/problem+json" },
        },
      ),
    ),
  );
  client.setConfig({ fetch });
  return fetch;
}

test("a server error on an unrendered field shows and does not block the next submit", async () => {
  const fetch = respondWith([
    { detail: "Unable to extract tag", pointer: "#/pets/0" },
  ]);
  await renderWithQuery(<PetsForm clientValidation={false} name="Ada" />);
  const save = page.getByRole("button", { name: "Save" });
  await save.click();
  await expect
    .element(page.getByRole("alert"))
    .toHaveTextContent("pets[0]: Unable to extract tag");
  await save.click();
  await expect.poll(() => fetch).toHaveBeenCalledTimes(2);
});

test("two server errors on one field both show until it changes", async () => {
  respondWith([
    { detail: "Too many lives", pointer: "#/pets/0/lives" },
    { detail: "Lives must be odd", pointer: "#/pets/0/lives" },
  ]);
  await renderWithQuery(<PetsForm clientValidation name="Ada" />);
  const save = page.getByRole("button", { name: "Save" });
  const lives = page.getByLabelText("Lives");
  await save.click();
  await expect.element(lives).toHaveAccessibleDescription(/Too many lives/);
  await expect.element(lives).toHaveAccessibleDescription(/Lives must be odd/);
  await lives.fill("3");
  await expect.element(page.getByRole("alert")).not.toBeInTheDocument();
  await save.click();
  await expect.element(lives).toHaveAccessibleDescription(/Too many lives/);
});

test("a client error shows once, at its field or else at form level", async () => {
  await renderWithQuery(<PetsForm clientValidation name="Ada" />);
  const lives = page.getByLabelText("Lives");
  const alerts = () =>
    page
      .getByRole("alert")
      .elements()
      .map((alert) => alert.textContent);
  await lives.fill("10");
  await page.getByRole("button", { name: "Save" }).click();
  await expect.element(lives).toHaveAccessibleDescription(/Too big/);
  expect(alerts()).toEqual(["Too big: expected number to be <=9"]);
  // The generated union reports a cleared number on pets[0], which no field renders.
  await lives.fill("");
  await expect.poll(alerts).toEqual(["Invalid input"]);
});
