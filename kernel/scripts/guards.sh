#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
#
# Proof hygiene for the kernel:
#  1. no sorry / admit / native_decide anywhere (native_decide trusts the compiler, not the kernel)
#  2. every public theorem depends only on Lean's three standard axioms
set -euo pipefail
cd "$(dirname "$0")/.."

if grep -rnE '\b(sorry|admit|native_decide)\b' --include='*.lean' Murtvi Corpus 2>/dev/null; then
  echo "guards: forbidden tactic found" >&2; exit 1
fi

out=$(lake env lean scripts/Axioms.lean)
echo "$out"
allowed='^(propext|Classical\.choice|Quot\.sound)$'
bad=$(echo "$out" | grep -oE '\[[^]]*\]' | tr -d '[]' | tr ',' '\n' | sed 's/^ *//' | grep -vE "$allowed" | grep -v '^$' || true)
if [ -n "$bad" ]; then
  echo "guards: unexpected axioms: $bad" >&2; exit 1
fi
if echo "$out" | grep -q "does not depend on any axioms\|sorryAx"; then
  echo "$out" | grep -q sorryAx && { echo "guards: sorryAx" >&2; exit 1; }
fi
echo "guards: ok"
