#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: AGPL-3.0-only
#
# Creates the КЕП gateway next to the site (docs/runbook-kep-gateway.md). Run by the owner, once,
# step by step: it prints what it does and stops before each DNS step.
#   bash kep-gateway/azure-setup.sh
#
# Azure Container Instances, not Container Apps: the Container Apps HTTP ingress asks browsers for
# a client certificate under a fixed list of 200+ foreign CAs with no Bulgarian one, and Chrome then
# offers no card certificate at all; its TCP ingress cannot use ports 80 and 443. The container
# group terminates TLS itself on 443 (Let's Encrypt, http-01 on 80) and asks with an empty CA list.
# 0.25 vCPU / 0.5 GiB, always on (about 12 USD a month of credits), plus a storage account of a
# few kilobytes for the certificates and the gateway secret (cents).
set -euo pipefail

RG=${RG:-koigonapisa}
LOCATION=${LOCATION:-germanywestcentral}
MAIN_APP=${MAIN_APP:-koigonapisa}
HOST=${HOST:-kep.koigonapisa.bg}
LABEL=${LABEL:-koigonapisa-kep}
SA=${SA:-koigonapisakepcerts}
CONTAINER=kep-certs
IMAGE=${IMAGE:-ghcr.io/alethialabs-io/koigonapisa-kep:latest}
FQDN="${LABEL}.${LOCATION}.azurecontainer.io"
STORE="https://${SA}.blob.core.windows.net/${CONTAINER}"
HERE=$(cd "$(dirname "$0")" && pwd)

pause() { read -r -p "$1 [Enter to go on] " _; }

# 1. The store: no shared keys, no public access; only managed identities and the owner, by role.
az storage account create -g "$RG" -n "$SA" -l "$LOCATION" --sku Standard_LRS --kind StorageV2 --min-tls-version TLS1_2 \
  --allow-blob-public-access false --allow-shared-key-access false --https-only true -o none
SA_ID=$(az storage account show -g "$RG" -n "$SA" --query id -o tsv)
SCOPE="${SA_ID}/blobServices/default/containers/${CONTAINER}"
az rest --method put --url "https://management.azure.com${SCOPE}?api-version=2023-05-01" --body '{}' -o none
ME=$(az ad signed-in-user show --query id -o tsv)
az role assignment create --assignee-object-id "$ME" --assignee-principal-type User --role "Storage Blob Data Contributor" --scope "$SCOPE" -o none
echo "store: $STORE (role assignments can take a few minutes)"

# 2. The gateway, first only on its Azure name (HOSTS without $HOST: no certificate attempts for a
#    name whose DNS still points elsewhere). Its identity may read and write the store.
HOSTS="$FQDN" bash "$HERE/aci-deploy.sh" "$IMAGE" --role "Storage Blob Data Contributor" --scope "$SCOPE"

# 3. The shared gateway secret: new, random, never LAWYER_SECRET. Held only in the store and in the
#    main site's secrets; never printed.
GSECRET=$(openssl rand -hex 32)
until az rest --method put --url "${STORE}/gateway-secret" --resource https://storage.azure.com \
  --headers x-ms-blob-type=BlockBlob x-ms-version=2023-11-03 Content-Type=text/plain --body @<(printf %s "$GSECRET") -o none 2>/dev/null; do
  echo "waiting for the store's role assignment..."; sleep 20
done
az container restart -g "$RG" -n koigonapisa-kep-aci -o none

pause "Wait a minute, then run the checks in docs/runbook-kep-gateway.md §3 against https://${FQDN}. Go on only if they pass; otherwise press Ctrl-C."

# 4. The hostname: DNS only (Cloudflare's grey cloud: the proxy would end TLS and drop the client certificate).
echo "DNS for ${HOST}:"
echo "  CNAME ${HOST} -> ${FQDN}   (DNS only, no proxy; remove any old asuid/_dnsauth TXT records later)"
pause "Change the record, wait until it resolves to $(az container show -g "$RG" -n koigonapisa-kep-aci --query ipAddress.ip -o tsv)."
bash "$HERE/aci-deploy.sh" "$IMAGE"
echo "The first visit to https://${HOST} gets its certificate within a few seconds:"
echo "  echo | openssl s_client -connect ${HOST}:443 -servername ${HOST} | grep -E 'CN|client certificate CA'"
pause "https://${HOST}/healthz answers."

# 5. The main site: where the gateway is, and the same secret. This turns the card route on.
az containerapp secret set -g "$RG" -n "$MAIN_APP" --secrets kep-gateway-secret="$GSECRET" -o none
az containerapp update -g "$RG" -n "$MAIN_APP" \
  --set-env-vars KEP_GATEWAY_URL="https://${HOST}" KEP_GATEWAY_SECRET=secretref:kep-gateway-secret -o none
unset GSECRET
echo "Done. Last: gh variable set KEP_RUNTIME --body aci --repo alethialabs-io/koigonapisa"
echo "          gh variable set KEP_DEPLOY --body on --repo alethialabs-io/koigonapisa"
