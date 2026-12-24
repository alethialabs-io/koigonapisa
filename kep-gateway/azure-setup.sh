#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: AGPL-3.0-only
#
# Creates the КЕП gateway's container app next to the site (docs/runbook-kep-gateway.md). Run by
# the owner, once, step by step: it prints what it does and stops before each DNS step.
#   bash kep-gateway/azure-setup.sh
# Consumption plan, scale to zero, 0.25 vCPU / 0.5 GiB, at most one replica: idle costs nothing,
# a sign-in uses a few vCPU-seconds, far inside the plan's monthly free grant.
set -euo pipefail

RG=${RG:-koigonapisa}
MAIN_APP=${MAIN_APP:-koigonapisa}
APP=${APP:-koigonapisa-kep}
HOST=${HOST:-kep.zakon.alethialabs.io}
MAIN_ORIGIN=${MAIN_ORIGIN:-https://zakon.alethialabs.io}
IMAGE=${IMAGE:-ghcr.io/alethialabs-io/koigonapisa-kep:latest}
API=2025-01-01

pause() { read -r -p "$1 [Enter to go on] " _; }

ENV_ID=$(az containerapp show -g "$RG" -n "$MAIN_APP" --query properties.managedEnvironmentId -o tsv)
ENV_NAME=${ENV_ID##*/}
echo "environment: $ENV_NAME"

# 1. The shared gateway secret: new, random, never LAWYER_SECRET. Held only in the two apps' secrets.
GSECRET=$(openssl rand -hex 32)

# 2. The gateway app. External ingress on 8080, no replicas while idle.
az containerapp create -g "$RG" -n "$APP" --environment "$ENV_ID" --image "$IMAGE" \
  --ingress external --target-port 8080 --transport http \
  --min-replicas 0 --max-replicas 1 --cpu 0.25 --memory 0.5Gi \
  --secrets kep-gateway-secret="$GSECRET" \
  --env-vars KEP_GATEWAY_SECRET=secretref:kep-gateway-secret KEP_MAIN_ORIGIN="$MAIN_ORIGIN" -o none
FQDN=$(az containerapp show -g "$RG" -n "$APP" --query properties.configuration.ingress.fqdn -o tsv)
VERIFY=$(az containerapp show -g "$RG" -n "$APP" --query properties.customDomainVerificationId -o tsv)
echo "gateway: https://$FQDN"

# 3. The hostname, with a free managed certificate (TXT validation: no HTTP challenge, which the
#    client-certificate requirement would block).
echo "DNS for ${HOST}:"
echo "  CNAME ${HOST}            -> ${FQDN}"
echo "  TXT   asuid.${HOST}      -> ${VERIFY}"
pause "Create both records, wait until they resolve."
az containerapp hostname add -g "$RG" -n "$APP" --hostname "$HOST" -o none
az containerapp hostname bind -g "$RG" -n "$APP" --hostname "$HOST" --environment "$ENV_NAME" --validation-method TXT -o table || true
echo "If the bind printed a _dnsauth TXT value: create TXT _dnsauth.${HOST} with it, then run the bind again:"
echo "  az containerapp hostname bind -g $RG -n $APP --hostname $HOST --environment $ENV_NAME --validation-method TXT"
pause "The hostname shows a certificate (az containerapp hostname list -g $RG -n $APP)."

# 4. Require a client certificate at the ingress (not an option of the CLI: a PATCH).
APP_ID=$(az containerapp show -g "$RG" -n "$APP" --query id -o tsv)
az rest --method patch --url "https://management.azure.com${APP_ID}?api-version=${API}" \
  --body '{"properties":{"configuration":{"ingress":{"clientCertificateMode":"require"}}}}' -o none
az containerapp show -g "$RG" -n "$APP" --query properties.configuration.ingress.clientCertificateMode -o tsv

pause "Run the header check (docs/runbook-kep-gateway.md §3) now. Go on only if it passes; otherwise press Ctrl-C."

# 5. The main site: where the gateway is, and the same secret. This turns the card route on.
az containerapp secret set -g "$RG" -n "$MAIN_APP" --secrets kep-gateway-secret="$GSECRET" -o none
az containerapp update -g "$RG" -n "$MAIN_APP" \
  --set-env-vars KEP_GATEWAY_URL="https://${HOST}" KEP_GATEWAY_SECRET=secretref:kep-gateway-secret -o none
unset GSECRET
echo "Done. Last: gh variable set KEP_DEPLOY --body on --repo alethialabs-io/koigonapisa"
