#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: AGPL-3.0-only
#
# Creates or updates the КЕП gateway's container group (Azure Container Instances) with one image:
#   bash kep-gateway/aci-deploy.sh ghcr.io/alethialabs-io/koigonapisa-kep:<sha> [extra az flags]
# Used by kep-gateway/azure-setup.sh (once, with the role flags) and by the kep-gateway workflow.
# The gateway terminates TLS itself on 443 (its own Let's Encrypt certificate, http-01 on 80), so
# the handshake names no foreign CA (docs/runbook-kep-gateway.md). The definition holds no secret:
# the gateway secret, the ACME account and the certificates are blobs in KEP_CERT_STORE, read with
# the group's managed identity.
set -euo pipefail

IMAGE=${1:?image}
shift
RG=${RG:-koigonapisa}
NAME=${NAME:-koigonapisa-kep-aci}
LOCATION=${LOCATION:-germanywestcentral}
LABEL=${LABEL:-koigonapisa-kep}
FQDN="${LABEL}.${LOCATION}.azurecontainer.io"
HOSTS=${HOSTS:-kep.koigonapisa.bg,${FQDN}}
MAIN_ORIGIN=${MAIN_ORIGIN:-https://koigonapisa.bg}
STORE=${STORE:-https://koigonapisakepcerts.blob.core.windows.net/kep-certs}
ACME=${ACME:-https://acme-v02.api.letsencrypt.org/directory}

az container create -g "$RG" -n "$NAME" -l "$LOCATION" --image "$IMAGE" --os-type Linux \
  --cpu 0.25 --memory 0.5 --ports 80 443 --ip-address Public --dns-name-label "$LABEL" \
  --restart-policy Always --assign-identity \
  --environment-variables KEP_MAIN_ORIGIN="$MAIN_ORIGIN" KEP_TLS_HOSTS="$HOSTS" KEP_CERT_STORE="$STORE" \
    KEP_ACME_DIRECTORY="$ACME" TLS_PORT=443 HTTP_PORT=80 ${CA_HINTS:+KEP_CA_HINTS=$CA_HINTS} \
  "$@" -o none
echo "gateway: https://${FQDN} ($(az container show -g "$RG" -n "$NAME" --query ipAddress.ip -o tsv))"
