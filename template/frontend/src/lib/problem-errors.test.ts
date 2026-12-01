import { describe, expect, test } from "vitest";
import {
  formErrorsFromProblem,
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

describe("pointerToFieldName", () => {
  test.each([
    ["#/pets/0/lives", "pets[0].lives"],
    ["#/name", "name"],
    ["/name", "name"],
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
    expect(formErrorsFromProblem(problem)).toEqual({
      fields: {
        "pets[0].lives": { message: "Input should be less than or equal to 9" },
      },
    });
  });

  test("body errors on one field keep every message, in order", () => {
    const problem = validation([
      { detail: "Value error, too short", pointer: "#/name", location: "body" },
      {
        detail: "Value error, not a name",
        pointer: "#/name",
        location: "body",
      },
    ]);
    expect(formErrorsFromProblem(problem)).toEqual({
      fields: {
        name: { message: "Value error, too short Value error, not a name" },
      },
    });
  });

  test("a validation problem with no errors shows its detail", () => {
    expect(formErrorsFromProblem(validation([]))).toEqual({
      form: "Request validation failed.",
      fields: {},
    });
  });

  test("a validation problem with no errors and no detail is a generic form error", () => {
    expect(formErrorsFromProblem({ ...validation([]), detail: null })).toEqual({
      form: GENERIC_ERROR,
      fields: {},
    });
  });

  test("a field error and an error that names no field both show", () => {
    const problem = validation([
      {
        detail: "Input should be less than or equal to 9",
        pointer: "#/pets/0/lives",
        location: "body",
      },
      { detail: "Field required", pointer: "#/q", location: "query" },
    ]);
    expect(formErrorsFromProblem(problem)).toEqual({
      form: "Field required",
      fields: {
        "pets[0].lives": { message: "Input should be less than or equal to 9" },
      },
    });
  });

  test("errors that name no form field become the form error", () => {
    const problem = validation([
      { detail: "JSON decode error", pointer: "#", location: "body" },
      { detail: "Field required", pointer: "#/q", location: "query" },
    ]);
    expect(formErrorsFromProblem(problem)).toEqual({
      form: "JSON decode error Field required",
      fields: {},
    });
  });

  test("another problem shows its detail", () => {
    const problem = {
      type: "about:blank",
      title: "Conflict",
      status: 409,
      detail: "An owner with this name already exists.",
    };
    expect(formErrorsFromProblem(problem)).toEqual({
      form: "An owner with this name already exists.",
      fields: {},
    });
  });

  test.each([
    [new TypeError("Failed to fetch")],
    [{ type: "about:blank", title: "Internal Server Error", status: 500 }],
    ["<html>Bad Gateway</html>"],
  ])("anything else is a generic form error", (error) => {
    expect(formErrorsFromProblem(error)).toEqual({
      form: GENERIC_ERROR,
      fields: {},
    });
  });
});
