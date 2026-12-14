import { type AnyFormApi, FieldApi, FormApi } from "@tanstack/react-form";
import { describe, expect, test } from "vitest";
import { z } from "zod";
import {
  formErrorsFromProblem,
  formErrorsFromSchema,
  GENERIC_ERROR,
  pointerToFieldName,
} from "./problem-errors";

const validation = (errors: unknown[]) => ({
  type: "about:blank",
  title: "Unprocessable Content",
  status: 422,
  detail: "Request validation failed.",
  errors,
});

const rendered = (...names: string[]) =>
  ({
    fieldInfo: Object.fromEntries(
      names.map((name) => [name, { instance: {} }]),
    ),
  }) as unknown as AnyFormApi;

describe("pointerToFieldName", () => {
  test.each([
    ["#/pets/0/lives", "pets[0].lives"],
    ["#/name", "name"],
    ["#/labels/a~1b~0c", "labels.a/b~c"],
    ["#", ""],
  ])("%s becomes %s", (pointer, name) =>
    expect(pointerToFieldName(pointer)).toBe(name),
  );
});

describe("formErrorsFromProblem", () => {
  test("body errors land on their fields", () => {
    const problem = validation([
      {
        detail: "Input should be less than or equal to 9",
        pointer: "#/pets/0/lives",
        location: "body",
      },
    ]);
    expect(formErrorsFromProblem(problem, rendered("pets[0].lives"))).toEqual({
      fields: {
        "pets[0].lives": { message: "Input should be less than or equal to 9" },
      },
    });
  });

  test("errors that name no form field become the form error", () => {
    const problem = validation([
      { detail: "JSON decode error", pointer: "#", location: "body" },
      { detail: "Field required", pointer: "#/name", location: "body" },
      { detail: "Field required", pointer: "#/name", location: "query" },
      { detail: "Field required", pointer: "#/owner_id", location: "path" },
      { detail: "Field required", pointer: "#/x-token", location: "header" },
      { detail: "Field required", pointer: "#/session", location: "cookie" },
    ]);
    expect(formErrorsFromProblem(problem, rendered("pets[0].lives"))).toEqual({
      form: "JSON decode error; name: Field required; name: Field required; owner_id: Field required; x-token: Field required; session: Field required",
      fields: {},
    });
  });

  test("a query error never lands on a field of the same name", () => {
    const problem = validation([
      { detail: "Field required", pointer: "#/name", location: "query" },
    ]);
    expect(formErrorsFromProblem(problem, rendered("name"))).toEqual({
      form: "name: Field required",
      fields: {},
    });
  });

  test("a body error on a field the form does not render becomes the form error", () => {
    const problem = validation([
      {
        detail: "Unable to extract tag",
        pointer: "#/pets/0",
        location: "body",
      },
      {
        detail: "Too many lives",
        pointer: "#/pets/0/lives",
        location: "body",
      },
    ]);
    expect(formErrorsFromProblem(problem, rendered("pets[0].lives"))).toEqual({
      form: "pets[0]: Unable to extract tag",
      fields: { "pets[0].lives": { message: "Too many lives" } },
    });
  });

  test("another problem shows its detail", () => {
    const problem = {
      type: "about:blank",
      title: "Conflict",
      status: 409,
      detail: "An owner with this name already exists.",
    };
    expect(formErrorsFromProblem(problem, rendered("pets[0].lives"))).toEqual({
      form: "An owner with this name already exists.",
      fields: {},
    });
  });

  test.each([
    [new TypeError("Failed to fetch")],
    [{ type: "about:blank", title: "Internal Server Error", status: 500 }],
    ["<html>Bad Gateway</html>"],
  ])("anything else is a generic form error", (error) => {
    expect(formErrorsFromProblem(error, rendered("pets[0].lives"))).toEqual({
      form: GENERIC_ERROR,
      fields: {},
    });
  });
});

describe("formErrorsFromSchema", () => {
  const schema = z.object({
    name: z.string().min(1, "name required"),
    hidden: z.string().min(3, "hidden too short"),
    other: z.string().min(1, "other required"),
  });

  function mountedForm(defaultValues: z.infer<typeof schema>) {
    const submitted: unknown[] = [];
    const form = new FormApi({
      defaultValues,
      validators: {
        onSubmit: ({ formApi }) => formErrorsFromSchema(formApi, schema),
        onSubmitAsync: ({ value }) => {
          submitted.push(value);
          return Promise.resolve(null);
        },
      },
    });
    form.mount();
    new FieldApi({ form, name: "name" }).mount();
    return { form, submitted };
  }

  test("valid values have no errors", () => {
    const { form } = mountedForm({ name: "a", hidden: "long", other: "b" });
    expect(formErrorsFromSchema(form, schema)).toBeUndefined();
  });

  test("a rendered field keeps its issues and the rest join the form error", () => {
    const { form } = mountedForm({ name: "", hidden: "x", other: "" });
    expect(formErrorsFromSchema(form, schema)).toEqual({
      form: "hidden: hidden too short; other: other required",
      fields: { name: [expect.objectContaining({ message: "name required" })] },
    });
  });

  test("a schema issue on the whole value stays bare", () => {
    const { form } = mountedForm({ name: "a", hidden: "long", other: "b" });
    const rule = schema.refine(() => false, "values do not match");
    expect(formErrorsFromSchema(form, rule)).toEqual({
      form: "values do not match",
      fields: {},
    });
  });

  test("a schema error on an unrendered field shows, and the corrected form submits", async () => {
    const { form, submitted } = mountedForm({
      name: "a",
      hidden: "x",
      other: "b",
    });
    await form.handleSubmit();
    expect(form.state.errorMap.onSubmit).toBe("hidden: hidden too short");
    expect(submitted).toHaveLength(0);
    form.setFieldValue("hidden", "long enough");
    await form.handleSubmit();
    expect(submitted).toHaveLength(1);
  });
});
