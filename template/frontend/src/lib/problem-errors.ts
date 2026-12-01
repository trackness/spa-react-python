import { zProblem, zValidationProblem } from "@/client/zod.gen";

export const GENERIC_ERROR = "The request could not be completed. Try again.";

export type FormErrors = {
  form?: string;
  fields: Record<string, { message: string }>;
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

export function formErrorsFromProblem(error: unknown): FormErrors {
  const validation = zValidationProblem.safeParse(error);
  if (validation.success) {
    const fields: [string, { message: string }][] = [];
    const other: string[] = [];
    for (const { detail, pointer, location } of validation.data.errors) {
      const name = location === "body" ? pointerToFieldName(pointer) : "";
      if (name) fields.push([name, { message: detail }]);
      else other.push(detail);
    }
    const form = other.length > 0 ? { form: other.join(" ") } : {};
    return { ...form, fields: Object.fromEntries(fields) };
  }
  const problem = zProblem.safeParse(error);
  return {
    form: (problem.success && problem.data.detail) || GENERIC_ERROR,
    fields: {},
  };
}
