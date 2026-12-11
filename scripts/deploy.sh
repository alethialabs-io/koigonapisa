#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
# Deploy the committed HEAD to Vercel production. Vercel builds it on its own machines; only
# the tracked files are uploaded (no node_modules, no data/raw cache). Used until the Vercel
# GitHub app deploys on push.
#   scripts/deploy.sh            # production
#   scripts/deploy.sh preview    # a preview URL
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
if ! git diff --quiet HEAD; then echo "deploy: uncommitted changes are not deployed (HEAD is)" >&2; fi
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
git archive HEAD | tar -x -C "$dir"
cd "$dir"
scope=${VERCEL_SCOPE:-bobikenobi12s-projects}
npx -y vercel@latest link --yes --project murtvichlenove --scope "$scope" >/dev/null
if [ "${1:-prod}" = preview ]; then
  npx -y vercel@latest deploy --yes --scope "$scope"
else
  npx -y vercel@latest deploy --prod --yes --scope "$scope"
fi
