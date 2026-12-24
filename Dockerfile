# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: AGPL-3.0-only
#
# The site as one container: Next.js standalone server plus the static export it reads.
#   docker build -t koigonapisa . && docker run -p 3000:3000 koigonapisa
# Built and pushed to ghcr.io by .github/workflows/deploy-azure.yml, never on a laptop. The export
# (data/export) is not in git: the workflow downloads the release asset data/export.json names
# (scripts/export-store.py fetch) before the build.

FROM mirror.gcr.io/library/node:24-bookworm-slim AS build
WORKDIR /repo
RUN corepack enable
COPY . .
RUN pnpm install --frozen-lockfile --filter web...
# The store's cache (catalog, unit lists, search index: lib/data.ts) is written here by the build's
# prerendering and shipped in the image, so a new container does not read every act before its
# first answer (about a minute at 340 acts).
ENV NEXT_OUTPUT=standalone NEXT_TELEMETRY_DISABLED=1 MURTVI_CACHE_DIR=/repo/.store-cache
ARG NEXT_PUBLIC_SITE_URL=https://zakon.alethialabs.io
ENV NEXT_PUBLIC_SITE_URL=$NEXT_PUBLIC_SITE_URL
# The forum (docs/FORUM.md) is off unless the build says `on` (repository variable FORUM).
ARG NEXT_PUBLIC_FORUM=off
ENV NEXT_PUBLIC_FORUM=$NEXT_PUBLIC_FORUM
RUN pnpm --filter web build
# PDF.js for the КЕП sign-in (lib/lawyer-kep.ts runs it in a worker thread, resolved from the
# server's working directory): only the two files it loads, dereferenced from pnpm's store.
RUN mkdir -p /repo/pdfjs/legacy/build \
 && cp -L apps/web/node_modules/pdfjs-dist/package.json /repo/pdfjs/ \
 && cp -L apps/web/node_modules/pdfjs-dist/legacy/build/pdf.mjs apps/web/node_modules/pdfjs-dist/legacy/build/pdf.worker.mjs /repo/pdfjs/legacy/build/

FROM mirror.gcr.io/library/node:24-bookworm-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0 MURTVI_CACHE_DIR=/app/.store-cache
# Bounded heap: the data layer keeps only a catalog in memory and loads acts on demand (docs/RENDERING.md).
# The container has 2 GiB: a 1 GiB heap and 128 MB of act JSON in the LRU keep the large codes
# (ЗСВ, ЗДвП, ГПК …) parsed between requests instead of reading them again each time.
ENV NODE_OPTIONS=--max-old-space-size=1024 MURTVI_ACT_CACHE_MB=128
WORKDIR /app
COPY --from=build --chown=node:node /repo/apps/web/.next/standalone ./
COPY --from=build --chown=node:node /repo/apps/web/.next/static ./apps/web/.next/static
COPY --from=build --chown=node:node /repo/apps/web/public ./apps/web/public
COPY --from=build --chown=node:node /repo/data/export ./data/export
COPY --from=build --chown=node:node /repo/.store-cache ./.store-cache
COPY --from=build --chown=node:node /repo/pdfjs ./node_modules/pdfjs-dist
USER node
WORKDIR /app/apps/web
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s CMD node -e "fetch('http://127.0.0.1:3000/api/v1/index.json').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["node", "server.js"]
