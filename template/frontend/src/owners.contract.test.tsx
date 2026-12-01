import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { expect, test } from "vitest";
import { page } from "vitest/browser";
import { createOwner, listOwners } from "@/client";
import {
  createOwnerMutation,
  listOwnersOptions,
  listOwnersQueryKey,
} from "@/client/@tanstack/react-query.gen";
import { PetsForm } from "@/test/pets-form";
import { renderWithQuery, testQueryClient } from "@/test/render";

const unique = (prefix: string) => `${prefix} ${crypto.randomUUID()}`;

test("createOwner then listOwners return a typed owner", async () => {
  const name = unique("Ada");
  const created = await createOwner({
    body: { name, pets: [{ kind: "cat", name: "Tom", lives: 9 }] },
    throwOnError: true,
  });
  expect(created.response.status).toBe(201);
  expect(created.data.name).toBe(name);
  const { data } = await listOwners({ throwOnError: true });
  expect(data.find((owner) => owner.id === created.data.id)?.pets).toEqual([
    { kind: "cat", name: "Tom", lives: 9 },
  ]);
});

test("the generated zOwnerCreate rejects lives 10 before the request", async () => {
  const name = unique("Zed");
  const queryClient = testQueryClient();
  await renderWithQuery(<PetsForm clientValidation name={name} />, queryClient);
  await page.getByLabelText("Lives").fill("10");
  await page.getByRole("button", { name: "Save" }).click();
  await expect.element(page.getByRole("alert")).toBeVisible();
  await expect
    .element(page.getByRole("alert"))
    .not.toHaveTextContent("Input should be less than or equal to 9");
  expect(queryClient.getMutationCache().getAll()).toHaveLength(0);
});

test("FastAPI’s message lands on pets[0].lives", async () => {
  await renderWithQuery(
    <PetsForm clientValidation={false} name={unique("Kai")} />,
  );
  await page.getByLabelText("Lives").fill("10");
  await page.getByRole("button", { name: "Save" }).click();
  await expect
    .element(page.getByRole("alert"))
    .toHaveTextContent("Input should be less than or equal to 9");
  await expect
    .element(page.getByLabelText("Lives"))
    .toHaveAttribute("aria-invalid", "true");
  await expect
    .element(page.getByLabelText("Lives"))
    .toHaveAccessibleDescription("Input should be less than or equal to 9");
});

test("the backend's 409 detail shows as the form error", async () => {
  const queryClient = testQueryClient();
  await renderWithQuery(
    <PetsForm clientValidation name={unique("Mo")} />,
    queryClient,
  );
  await page.getByRole("button", { name: "Save" }).click();
  await expect
    .poll(() => queryClient.getMutationCache().getAll()[0]?.state.status)
    .toBe("success");
  await page.getByRole("button", { name: "Save" }).click();
  await expect
    .element(page.getByRole("alert"))
    .toHaveTextContent("An owner with this name already exists.");
});

function OwnersWithCreate({ name }: { name: string }) {
  const queryClient = useQueryClient();
  const owners = useQuery(listOwnersOptions());
  const create = useMutation({
    ...createOwnerMutation(),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: listOwnersQueryKey() }),
  });
  return (
    <>
      {owners.isSuccess && (
        <ul aria-label="Owners">
          {owners.data.map((owner) => (
            <li key={owner.id}>{owner.name}</li>
          ))}
        </ul>
      )}
      <button
        type="button"
        onClick={() => create.mutate({ body: { name, pets: [] } })}
      >
        Add owner
      </button>
    </>
  );
}

test("a mutation invalidates the generated list query key", async () => {
  const name = unique("Lin");
  await renderWithQuery(<OwnersWithCreate name={name} />);
  await expect
    .element(page.getByRole("list", { name: "Owners" }))
    .toBeInTheDocument();
  await expect.element(page.getByText(name)).not.toBeInTheDocument();
  await page.getByRole("button", { name: "Add owner" }).click();
  await expect.element(page.getByText(name)).toBeVisible();
});
