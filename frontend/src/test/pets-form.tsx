// A test-only fixture for the nested validation contract tests.
import { revalidateLogic, useForm } from "@tanstack/react-form";
import { useMutation } from "@tanstack/react-query";
import type { OwnerCreate } from "@/client/types.gen";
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
    validationLogic: revalidateLogic(),
    validators: {
      onDynamic: clientValidation ? zOwnerCreate : undefined,
      onSubmitAsync: async ({ value, formApi }) => {
        try {
          await createOwner.mutateAsync({ body: value });
          return null;
        } catch (error) {
          return formErrorsFromProblem(error, formApi);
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
      <form.Subscribe selector={(state) => state.errorMap}>
        {({ onDynamic, onSubmit }) => (
          <>
            <FieldError
              errors={Object.entries(onDynamic ?? {})
                .filter(
                  ([name]) =>
                    !form.fieldInfo[name as keyof typeof form.fieldInfo]
                      ?.instance,
                )
                .flatMap(([, issues]) => issues)}
            />
            <FieldError>{onSubmit}</FieldError>
          </>
        )}
      </form.Subscribe>
      <Button type="submit">Save</Button>
    </form>
  );
}
