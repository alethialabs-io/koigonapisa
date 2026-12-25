# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: AGPL-3.0-only
#
# The КЕП gateway (kep-gateway/server.ts): a few TypeScript files run by Node 24's type
# stripping, two npm packages, the trusted list. Built from the repository root:
#   docker build -f kep-gateway/Dockerfile -t kep-gateway .
# Built and pushed by .github/workflows/kep-gateway.yml, never on a laptop.

FROM mirror.gcr.io/library/node:24-bookworm-slim AS deps
WORKDIR /app
COPY kep-gateway/package.json kep-gateway/package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund

FROM mirror.gcr.io/library/node:24-bookworm-slim
LABEL org.opencontainers.image.source=https://github.com/alethialabs-io/koigonapisa
ENV NODE_ENV=production PORT=8080 KEP_TRUSTED_LIST=/app/kep-trusted-list.json
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY kep-gateway/package.json ./package.json
COPY kep-gateway/server.ts kep-gateway/acme.ts ./kep-gateway/
COPY apps/web/lib/kep-tls.ts apps/web/lib/kep-cert.ts apps/web/lib/seal.ts apps/web/lib/safe-fetch.ts apps/web/lib/lawyer-names.ts ./apps/web/lib/
COPY apps/web/data/kep-trusted-list.json ./kep-trusted-list.json
# Azure Container Instances maps no ports: the TLS mode listens on 443 and 80 itself, as user node
RUN apt-get update && apt-get install -y --no-install-recommends libcap2-bin \
  && setcap cap_net_bind_service=+ep /usr/local/bin/node \
  && apt-get purge -y libcap2-bin && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*
USER node
EXPOSE 8080 8443
HEALTHCHECK --interval=30s --timeout=5s CMD node -e "fetch('http://127.0.0.1:8080/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["node", "kep-gateway/server.ts"]
