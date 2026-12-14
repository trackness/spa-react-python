import { afterEach, expect, test } from "vitest";
import { page } from "vitest/browser";
import { client } from "@/client/client.gen";
import { PetsForm } from "@/test/pets-form";
import { renderWithQuery } from "@/test/render";

afterEach(() => {
  client.setConfig({ fetch: undefined });
});

test("a server error on an unrendered field shows and does not block the next submit", async () => {
  let calls = 0;
  client.setConfig({
    fetch: () => {
      calls += 1;
      return Promise.resolve(
        Response.json(
          {
            type: "about:blank",
            title: "Unprocessable Content",
            status: 422,
            detail: "Request validation failed.",
            errors: [
              {
                detail: "Unable to extract tag",
                pointer: "#/pets/0",
                location: "body",
              },
            ],
          },
          {
            status: 422,
            headers: { "Content-Type": "application/problem+json" },
          },
        ),
      );
    },
  });
  await renderWithQuery(<PetsForm clientValidation={false} name="Ada" />);
  const save = page.getByRole("button", { name: "Save" });
  await save.click();
  await expect
    .element(page.getByRole("alert"))
    .toHaveTextContent("pets[0]: Unable to extract tag");
  await save.click();
  await expect.poll(() => calls).toBe(2);
});
