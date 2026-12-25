#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
#
# Smoke test of a running site (.github/workflows/deploy-azure.yml runs it against the image on
# the runner, then staging, then production; docs/runbook-staging.md).
#   scripts/smoke-site.sh <base-url> [noindex|indexed]
# noindex: every page must carry X-Robots-Tag noindex and robots.txt must disallow / (staging).
# indexed: neither (production must never inherit staging's flag).
# Waits up to SMOKE_WAIT seconds (default 60) for the first answer: staging scales to zero.
set -u
base=${1:?base url}; base=${base%/}
mode=${2:-}
wait=${SMOKE_WAIT:-60}
deadline=$(( $(date +%s) + wait ))
until [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 30 "$base/" || true)" = 200 ]; do
  [ "$(date +%s)" -lt "$deadline" ] || { echo "no 200 from $base/ within ${wait}s"; exit 1; }
  sleep 5
done
fail=0
for p in / /akt/zdvp /akt/zdvp/chl-189z /api/v1/index.json /opengraph-image /vklyuchete-se /join.txt /za-yuristi /aktove /api/v1/acts /llms.txt; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 "$base$p"); echo "$code $p"
  [ "$code" = 200 ] || fail=1
done
# Donations are off unless SUPPORT_ENABLED=1 (lib/support.ts).
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 "$base/podkrepa"); echo "$code /podkrepa"
[ "$code" = 404 ] || fail=1
if [ -n "$mode" ]; then
  robots=$(curl -s --max-time 30 "$base/robots.txt")
  page=$(curl -s -o /dev/null -D - --max-time 60 "$base/akt/zdvp" | tr -d '\r' | grep -i '^x-robots-tag:' || true)
  echo "robots.txt: $(echo "$robots" | grep -iE '^(dis)?allow: /$' | head -1)"; echo "page: ${page:-no X-Robots-Tag}"
  if [ "$mode" = noindex ]; then
    echo "$robots" | grep -qx 'Disallow: /' || { echo "robots.txt does not disallow /"; fail=1; }
    echo "$page" | grep -qi noindex || { echo "pages are not marked noindex"; fail=1; }
  else
    echo "$robots" | grep -qx 'Disallow: /' && { echo "robots.txt disallows / on an indexed site"; fail=1; }
    echo "$page" | grep -qi noindex && { echo "an indexed site sends noindex"; fail=1; }
  fi
fi
exit $fail
