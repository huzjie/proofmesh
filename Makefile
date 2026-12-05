# proofmesh — make targets
#
# Everything here runs against the checkout with no third-party packages
# installed. If a target needs something that is not stdlib, that is a bug.

PY ?= python
CONFIG ?= configs/default.yaml
SEED ?= 20261205

.PHONY: help
help:
	@echo "proofmesh targets"
	@echo "  make doctor     - environment + rule + problem self-check"
	@echo "  make test       - run the unit test suite"
	@echo "  make bench      - run all three problem bundles, write reports/"
	@echo "  make sweep      - skill curve for the core bundle"
	@echo "  make ablate     - ablation table for the default config"
	@echo "  make examples   - run every example script in order"
	@echo "  make configs    - load every config in configs/ and print key numbers"
	@echo "  make clean      - drop caches, reports and store artefacts"
	@echo "  make check      - compile + test + doctor + examples (CI gate)"

.PHONY: doctor
doctor:
	$(PY) -m proofmesh doctor --config $(CONFIG)

.PHONY: test
test:
	$(PY) -m unittest discover -s tests -t . -q

.PHONY: bench
bench:
	$(PY) -m proofmesh bench --config $(CONFIG) --seed $(SEED) \
		--format markdown --out reports/bench.md
	$(PY) -m proofmesh bench --config $(CONFIG) --seed $(SEED) \
		--format json --out reports/bench.json

.PHONY: sweep
sweep:
	$(PY) -m proofmesh sweep --config $(CONFIG) --seed $(SEED) \
		--field core --out reports/sweep.txt

.PHONY: ablate
ablate:
	$(PY) -m proofmesh ablate --config $(CONFIG) --seed $(SEED) \
		--out reports/ablation.txt

.PHONY: examples
examples:
	@for f in examples/0*.py; do \
		echo "== $$f"; \
		PYTHONPATH=. $(PY) $$f >/dev/null || exit 1; \
	done
	@echo "all examples ok"

.PHONY: configs
configs:
	@for f in configs/*.yaml; do \
		echo "== $$f"; \
		PYTHONPATH=. $(PY) -m proofmesh doctor --config $$f | tail -3; \
	done

.PHONY: check
check:
	$(PY) -m compileall -q proofmesh tests examples scripts
	$(MAKE) test
	$(MAKE) doctor
	$(MAKE) examples

.PHONY: clean
clean:
	@bash scripts/strip_cache.sh
	@rm -rf reports proofmesh-store .pytest_cache build dist *.egg-info
	@echo "cleaned"

.PHONY: reports
reports:
	@mkdir -p reports
	$(MAKE) bench
	$(MAKE) sweep
	$(MAKE) ablate
