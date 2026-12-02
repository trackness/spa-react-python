import { once } from "node:events";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import type { TestProject } from "vitest/node";

declare module "vitest" {
  export interface ProvidedContext {
    otlpReceiverUrl: string;
  }
}

type Received = {
  path: string;
  contentType: string;
  status: number;
  text: string;
  hex: string;
};

export async function startOtlpReceiver(
  port: number,
): Promise<{ url: string; close(): Promise<void> }> {
  const records: Received[] = [];
  let status = 200;
  const server = createServer((request, response) => {
    response.setHeader(
      "Access-Control-Allow-Origin",
      request.headers.origin ?? "*",
    );
    response.setHeader("Access-Control-Allow-Methods", "GET, POST, DELETE");
    response.setHeader("Access-Control-Allow-Headers", "Content-Type");
    const chunks: Buffer[] = [];
    request.on("data", (chunk: Buffer) => chunks.push(chunk));
    request.on("end", () => {
      const path = request.url ?? "";
      const body = Buffer.concat(chunks);
      const statusPath = /^\/status\/(\d{3})$/.exec(path);
      if (request.method === "OPTIONS") {
        response.writeHead(204).end();
      } else if (
        request.method === "POST" &&
        (path === "/v1/traces" || path === "/v1/logs")
      ) {
        records.push({
          path,
          contentType: request.headers["content-type"] ?? "",
          status,
          text: body.toString("latin1"),
          hex: body.toString("hex"),
        });
        response
          .writeHead(status, { "Content-Type": "application/json" })
          .end("{}");
      } else if (request.method === "GET" && path === "/records") {
        response
          .writeHead(200, { "Content-Type": "application/json" })
          .end(JSON.stringify(records));
      } else if (request.method === "DELETE" && path === "/records") {
        records.length = 0;
        response.writeHead(204).end();
      } else if (request.method === "POST" && statusPath) {
        status = Number(statusPath[1]);
        response.writeHead(204).end();
      } else {
        response.writeHead(404).end();
      }
    });
  });
  server.listen(port, "127.0.0.1");
  await once(server, "listening");
  return {
    url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`,
    close: () =>
      new Promise((resolve, reject) =>
        server.close((error) => (error ? reject(error) : resolve())),
      ),
  };
}

export default async function setup(project: TestProject) {
  const receiver = await startOtlpReceiver(
    Number(new URL(project.getProvidedContext().otlpReceiverUrl).port),
  );
  return () => receiver.close();
}
