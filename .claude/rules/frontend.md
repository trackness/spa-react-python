---
paths:
  - "frontend/**/*"
---

# Frontend

- Call the backend only through the generated client, never a hand-written `fetch`.
- Queries are `useQuery(<operation>Options())`.
- Mutations come from `<operation>Mutation()` and invalidate `<operation>QueryKey()`.
- A route that preloads data does it in its loader with `context.queryClient.query({ ...<operation>Options(), staleTime: "static" })` and reads it in its component with `useSuspenseQuery(<operation>Options())`.
- Nontrivial forms use TanStack Form with shadcn's `Field` components, as `frontend/src/test/pets-form.tsx` does.
- FastAPI stays the authority on a form's values.
- A form's `onSubmit` validator is `({ formApi }) => formErrorsFromSchema(formApi, <schema>)`, from `@/lib/problem-errors`, with a generated `z*` schema and any form-only rules composed locally.
- A rule that compares two rendered fields, such as a confirmed password, goes on the field that shows its error, as an `onChange` validator with `onChangeListenTo` ([linked fields](https://tanstack.com/form/latest/docs/framework/react/guides/linked-fields)): an error that `onSubmit` puts on a field clears only when that field changes, so correcting the other one leaves the form locked.
- A form sends its request in `onSubmitAsync`, because only validators can put the server's errors on fields.
- `onSubmitAsync` returns `null` on success and `formErrorsFromProblem(error, formApi)` on failure.
- A form's `onSubmit` holds only what follows success, such as navigation.
- Render each field's errors and the form-level error with `FieldError`. The form-level error is `state.errorMap.onSubmit` when that is a string: a problem's detail such as a 409's, an error on a field the form does not render, after that field's name (`pets[0]: Unable to extract tag`), or the generic message.
- Any route that reads URL search parameters validates them with a Zod schema through the route's `validateSearch`.
- Add shadcn components with `pnpm dlx shadcn@latest add <name>` in `frontend/`, then run `task format`.
- Test placement: `*.test.ts` run in Node, `*.test.tsx` in Chromium, `*.contract.test.tsx` against the real backend, and Playwright tests in `frontend/e2e/`.
- Nothing under `src/routes/` is a test, because every file there becomes a route.
