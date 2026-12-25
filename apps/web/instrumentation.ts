// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { Instrumentation } from "next";

/**
 * Server errors as one JSON line each on stderr (#81), in the Container Apps log stream:
 * `az containerapp logs show -g koigonapisa -n koigonapisa --tail 300 | grep request-error`.
 * (The environment has no Log Analytics workspace, which would be billed; logs are not kept.)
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
