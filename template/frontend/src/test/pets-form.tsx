// A test-only fixture for FE-08, the nested validation contract tests.
import { useForm } from "@tanstack/react-form";
import { useMutation } from "@tanstack/react-query";
import type { OwnerCreate } from "@/client";
import { createOwnerMutation } from "@/client/@tanstack/react-query.gen";
import { zOwnerCreate } from "@/client/zod.gen";
import { Button } from "@/components/ui/button";
import { Field, FieldError, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { formErrorsFromProblem } from "@/lib/problem-errors";

export function PetsForm({
  clientValidation,
  name,
}: {
  clientValidation: boolean;
  name: string;
}) {
  const createOwner = useMutation(createOwnerMutation());
  const defaultValues: OwnerCreate = {
    name,
    pets: [{ kind: "cat", name: "Tom", lives: 1 }],
  };
  const form = useForm({
    defaultValues,
    validators: {
      onSubmit: clientValidation ? zOwnerCreate : undefined,
      onSubmitAsync: async ({ value }) => {
        try {
          await createOwner.mutateAsync({ body: value });
          return null;
        } catch (error) {
          return formErrorsFromProblem(error);
        }
      },
    },
  });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void form.handleSubmit();
      }}
    >
      <form.Field name="pets[0].lives">
        {(field) => {
          const isInvalid =
            field.state.meta.isTouched && !field.state.meta.isValid;
          const errorId = `${field.name}-error`;
          return (
            <Field data-invalid={isInvalid}>
              <FieldLabel htmlFor={field.name}>Lives</FieldLabel>
              <Input
                id={field.name}
                name={field.name}
                type="number"
                value={Number.isNaN(field.state.value) ? "" : field.state.value}
                aria-invalid={isInvalid}
                aria-describedby={isInvalid ? errorId : undefined}
                onBlur={field.handleBlur}
                onChange={(event) =>
                  field.handleChange(event.target.valueAsNumber)
                }
              />
              {isInvalid && (
                <FieldError id={errorId} errors={field.state.meta.errors} />
              )}
            </Field>
          );
        }}
      </form.Field>
      <form.Subscribe selector={(state) => state.errorMap.onSubmit}>
        {(error) =>
          // The schema's issues land here too, keyed by field; only the form's own message is a string.
          typeof error === "string" && (
            <FieldError errors={[{ message: error }]} />
          )
        }
      </form.Subscribe>
      <Button type="submit">Save</Button>
    </form>
  );
}
