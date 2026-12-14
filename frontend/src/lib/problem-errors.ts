import type { AnyFormApi } from "@tanstack/react-form";
import { zProblem, zValidationProblem } from "@/client/zod.gen";

export const GENERIC_ERROR = "The request could not be completed. Try again.";

export type FormErrors = {
  form?: string;
  fields: Record<string, { message: string } | { message: string }[]>;
};

export function pointerToFieldName(pointer: string): string {
  return pointer
    .replace(/^#\/?/, "")
    .split("/")
    .map((token) => token.replaceAll("~1", "/").replaceAll("~0", "~"))
    .reduce(
      (name, token, index) =>
        /^\d+$/.test(token)
          ? `${name}[${token}]`
          : index === 0
            ? token
            : `${name}.${token}`,
      "",
    );
}

// Nothing shows or clears an error under an unrendered name in `fields`, so it would block every later submit.
function isRendered(
  formApi: Pick<AnyFormApi, "fieldInfo">,
  name: string,
): boolean {
  return Boolean(formApi.fieldInfo[name]?.instance);
}

// The form-level error stands away from any field, so it names the one it is about.
function formMessage(name: string, message: string): string {
  return name ? `${name}: ${message}` : message;
}

export function formErrorsFromProblem(
  error: unknown,
  formApi: Pick<AnyFormApi, "fieldInfo">,
): FormErrors {
  const validation = zValidationProblem.safeParse(error);
  if (validation.success) {
    const fields: [string, { message: string }][] = [];
    const other: string[] = [];
    for (const { detail, pointer, location } of validation.data.errors) {
      const name = pointerToFieldName(pointer);
      if (location === "body" && isRendered(formApi, name))
        fields.push([name, { message: detail }]);
      else other.push(formMessage(name, detail));
    }
    const form = other.length > 0 ? { form: other.join("; ") } : {};
    return { ...form, fields: Object.fromEntries(fields) };
  }
  const problem = zProblem.safeParse(error);
  return {
    form: (problem.success && problem.data.detail) || GENERIC_ERROR,
    fields: {},
  };
}

export function formErrorsFromSchema(
  formApi: Pick<AnyFormApi, "fieldInfo" | "parseValuesWithSchema">,
  schema: Parameters<AnyFormApi["parseValuesWithSchema"]>[0],
): FormErrors | undefined {
  const issues = formApi.parseValuesWithSchema(schema);
  if (!issues) return undefined;
  const fields: FormErrors["fields"] = {};
  const other: string[] = [];
  for (const [name, fieldIssues] of Object.entries(issues.fields)) {
    if (isRendered(formApi, name)) fields[name] = fieldIssues;
    else
      other.push(
        ...fieldIssues.map((issue) => formMessage(name, issue.message)),
      );
  }
  const form = other.length > 0 ? { form: other.join("; ") } : {};
  return { ...form, fields };
}
