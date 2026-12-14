import { ErrorsInstrumentation } from "@opentelemetry/browser-instrumentation/experimental/errors";
import { FetchInstrumentation } from "@opentelemetry/browser-instrumentation/experimental/fetch";
import { startBrowserSdk } from "@opentelemetry/browser-sdk";
import { isNotFound } from "@tanstack/react-router";
import type { RootOptions } from "react-dom/client";
import { redactUrl } from "./redact";

type TelemetryConfig = {
  logsEndpoint: string | null;
  tracesEndpoint: string | null;
  serviceName: string;
};

declare global {
  interface Window {
    __RUNTIME_CONFIG__?: { telemetry?: TelemetryConfig };
  }
}

export function startTelemetry(config: TelemetryConfig | undefined) {
  if (!config?.logsEndpoint && !config?.tracesEndpoint) return undefined;
  const { logsEndpoint, tracesEndpoint, serviceName } = config;
  return startBrowserSdk({
    serviceName,
    logs: logsEndpoint ? { exportConfig: { url: logsEndpoint } } : undefined,
    traces: tracesEndpoint
      ? { exportConfig: { url: tracesEndpoint } }
      : undefined,
    instrumentations: [
      new ErrorsInstrumentation(),
      new FetchInstrumentation({ sanitizeUrl: redactUrl }),
    ],
  });
}

// ErrorsInstrumentation records what reaches reportError, where React already sends uncaught errors.
export const productionErrorHandlers: RootOptions = {
  onCaughtError(error) {
    if (!isNotFound(error)) reportError(error);
  },
  // React wraps some recoverable errors; the original is in `cause`.
  onRecoverableError(error) {
    reportError(error instanceof Error && error.cause ? error.cause : error);
  },
};

startTelemetry(window.__RUNTIME_CONFIG__?.telemetry);
