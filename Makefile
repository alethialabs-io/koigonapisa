# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
# Cross-language entry points. Light targets run locally; heavy ones run on GitHub Actions
# (see CONTRIBUTING.md#heavy-jobs).
.PHONY: help test web export fetch-export blast certify-remote web-remote deploy

help:              ## List the targets
	@grep -E '^[a-z-]+:.*##' Makefile | sed 's/:.*## /\t/'

test:              ## Pipeline and web unit tests (light)
	cd pipeline && uv run pytest -q
	pnpm --filter web test

web:               ## Site on http://localhost:3020 (dev server)
	pnpm --filter web dev

fetch-export:      ## Download the certified export named by data/export.json into data/export
	python3 scripts/export-store.py fetch

export:            ## Rebuild acts from ДВ into data/export: make export ACTS="zdvp gpk"
	cd pipeline && uv run murtvi export $(ACTS)

blast:             ## What a draft bill would break: make blast BILL=167643 ACT=zdvp
	cd pipeline && uv run murtvi blast $(BILL) --slug $(ACT)

certify-remote:    ## Lean-certify data/export on Actions and push it back to this branch
	gh workflow run heavy.yml -f ref=$$(git branch --show-current) -f job=certify

web-remote:        ## Production build and Lighthouse on Actions
	gh workflow run heavy.yml -f ref=$$(git branch --show-current) -f job=web

deploy:            ## Deploy main to Azure Container Apps (also runs on every push to main that touches the web)
	gh workflow run deploy-azure.yml --ref main
