import { ErrorsInstrumentation } from "@opentelemetry/browser-instrumentation/experimental/errors";
import { FetchInstrumentation } from "@opentelemetry/browser-instrumentation/experimental/fetch";
import { startLogsSdk } from "@opentelemetry/browser-sdk/logs";
import { startTracesSdk } from "@opentelemetry/browser-sdk/traces";
import { redactUrl } from "./redact";

export type TelemetryConfig = {
  logsEndpoint: string | null;
  tracesEndpoint: string | null;
  serviceName: string;
};

export type TelemetryHandle = { shutdown(): Promise<void> };

declare global {
  interface Window {
    __RUNTIME_CONFIG__?: { telemetry?: TelemetryConfig };
  }
}

// Each signal starts on its own: startBrowserSdk would export a signal without an endpoint to localhost:4318.
export function initTelemetry(
  config: TelemetryConfig | undefined,
): TelemetryHandle | undefined {
  if (!config?.logsEndpoint && !config?.tracesEndpoint) return undefined;
  const { logsEndpoint, tracesEndpoint, serviceName } = config;
  const sdks: TelemetryHandle[] = [];
  const instrumentations: { disable(): void }[] = [];
  if (logsEndpoint) {
    const sdk = startLogsSdk({
      serviceName,
      exportConfig: { url: logsEndpoint },
    });
    const errors = new ErrorsInstrumentation();
    errors.enable({ loggerProvider: sdk.loggerProvider });
    sdks.push(sdk);
    instrumentations.push(errors);
  }
  if (tracesEndpoint) {
    const sdk = startTracesSdk({
      serviceName,
      exportConfig: { url: tracesEndpoint },
    });
    // The instrumentation compares a request's normalized href with each string exactly.
    const ignoreUrls = [logsEndpoint, tracesEndpoint].flatMap((endpoint) =>
      endpoint ? [new URL(endpoint).href] : [],
    );
    const fetches = new FetchInstrumentation({
      ignoreUrls,
      sanitizeUrl: redactUrl,
    });
    fetches.enable({
      tracerProvider: sdk.tracerProvider,
      propagator: sdk.propagator,
    });
    sdks.push(sdk);
    instrumentations.push(fetches);
  }
  return {
    async shutdown() {
      for (const instrumentation of instrumentations) instrumentation.disable();
      await Promise.all(sdks.map((sdk) => sdk.shutdown()));
    },
  };
}
