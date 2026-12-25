#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
#
# Roll a container app in resource group koigonapisa to an image and wait until the revision
# serving it is ready (.github/workflows/deploy-azure.yml; docs/runbook-staging.md).
#   scripts/roll-app.sh <app> <image>
set -eu
app=${1:?app}; image=${2:?image}; rg=${RG:-koigonapisa}
az containerapp update -g "$rg" -n "$app" --image "$image" -o none
for _ in $(seq 1 60); do
  read -r latest ready running img < <(az containerapp show -g "$rg" -n "$app" \
    --query "[properties.latestRevisionName, properties.latestReadyRevisionName, properties.runningStatus, properties.template.containers[0].image]" -o tsv | tr '\n' ' '; echo)
  echo "$app: latest=$latest ready=$ready status=$running image=$img"
  [ "$img" = "$image" ] && [ "$latest" = "$ready" ] && exit 0
  sleep 10
done
echo "$app: the revision with $image did not become ready"; exit 1
