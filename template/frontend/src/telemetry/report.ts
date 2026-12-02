import { logs, SeverityNumber } from "@opentelemetry/api";
import { isNotFound } from "@tanstack/react-router";

export function reportCaughtError(
  error: unknown,
  errorInfo: { componentStack?: string | null },
): void {
  if (isNotFound(error)) return;
  const exception =
    error instanceof Error
      ? {
          "exception.type": error.name,
          "exception.message": error.message,
          "exception.stacktrace": error.stack,
        }
      : { "exception.message": String(error) };
  logs.getLogger("react").emit({
    eventName: "exception",
    severityNumber: SeverityNumber.ERROR,
    severityText: "ERROR",
    attributes: {
      ...exception,
      "react.component_stack": errorInfo.componentStack,
    },
  });
  // Supplying a root error option replaces React's own console logging.
  console.error(error);
}
