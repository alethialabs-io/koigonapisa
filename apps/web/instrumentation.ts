// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

import type { Instrumentation } from "next";

/**
 * Server errors as one JSON line each on stderr (#81), which Azure Container Apps keeps in its
 * log stream and Log Analytics: `ContainerAppConsoleLogs_CL | where Log_s has "request-error"`.
 * Only the route and the error: no query string, headers or body, so no personal data.
 */
export const onRequestError: Instrumentation.onRequestError = (err, request, context) => {
  const e = err as Error & { digest?: string };
  console.error(
    JSON.stringify({
      event: "request-error",
      at: new Date().toISOString(),
      method: request.method,
      path: request.path.split("?")[0],
      route: context.routePath,
      kind: context.routeType,
      error: e.name,
      message: String(e.message).slice(0, 500),
      digest: e.digest,
      stack: e.stack?.split("\n").slice(0, 6).join("\n"),
    }),
  );
};
