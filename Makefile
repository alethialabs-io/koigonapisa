# Cross-language entry points. See docs/BLUEPRINT.md.
.PHONY: kernel kernel-guards pipeline-test web ingest reproduce

kernel:            ## Build and check every Lean proof
	cd kernel && lake build

kernel-guards:     ## Fail on sorry/admit/native_decide; audit axioms
	./kernel/scripts/guards.sh

pipeline-test:
	cd pipeline && uv run pytest

web:
	pnpm --filter web dev

ingest:            ## make ingest ACT=zna
	cd pipeline && uv run murtvi ingest $(ACT)

reproduce:         ## make reproduce ACT=zna — rebuild from raw manifests and diff findings
	cd pipeline && uv run murtvi reproduce $(ACT)
