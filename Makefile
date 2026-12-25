SHELL := /bin/bash

ROOT := $(CURDIR)
TOOL := artifacts/tools/oracle
TOOL_DB := artifacts/tools/.blood-db
TOOL_OFFLINE_DB := artifacts/tools/.blood-db-offline
ORACLE_PREFIX := artifacts/oracle/install
EMACS_BUILD := artifacts/oracle/build
SCRIPTS := $(wildcard scripts/oracle/*.blood)
TRACKER ?= /home/veschin/.gemini/config/skills/rdd/scripts/todo.py

.PHONY: all build check test tool oracle-build oracle-install oracle-freeze \
	oracle-verify oracle-baseline oracle-repro oracle-offline ert-smoke \
	validate g01

all: g01

build: tool

tool: $(TOOL)

$(TOOL): $(SCRIPTS) workspace.blood package.blood package.lock
	@mkdir -p artifacts/tools
	rm -rf $(TOOL_DB)
	blood --db $(TOOL_DB) check
	blood --db $(TOOL_DB) --frozen build oracle.main -o $@

check:
	blood check

test: $(TOOL)
	blood check
	blood --frozen test

oracle-build:
	cd $(ROOT)/emacs && ./autogen.sh
	mkdir -p $(EMACS_BUILD)
	cd $(EMACS_BUILD) && $(ROOT)/emacs/configure \
		--prefix=$(ROOT)/$(ORACLE_PREFIX) \
		--with-x=no --without-compress-install
	$(MAKE) -C $(EMACS_BUILD)
	$(MAKE) -C $(EMACS_BUILD) install

oracle-install: $(ORACLE_PREFIX)/bin/emacs

$(ORACLE_PREFIX)/bin/emacs:
	$(MAKE) oracle-build

oracle-freeze: $(TOOL)
	$(TOOL) freeze --root $(ROOT)

oracle-verify: $(TOOL)
	$(TOOL) verify --root $(ROOT)

oracle-baseline: $(TOOL)
	$(TOOL) baseline --root $(ROOT)

oracle-repro: $(TOOL)
	$(TOOL) repro --root $(ROOT)
	cmp $(TOOL) artifacts/oracle/repro/a/oracle
	cmp $(TOOL) artifacts/oracle/repro/b/oracle

oracle-offline: $(TOOL)
	rm -rf $(TOOL_OFFLINE_DB)
	$(TOOL) offline -- blood --db $(TOOL_OFFLINE_DB) check
	$(TOOL) offline -- blood --db $(TOOL_OFFLINE_DB) --frozen test
	rm -rf $(TOOL_OFFLINE_DB)
	$(TOOL) offline -- blood --db $(TOOL_OFFLINE_DB) check
	$(TOOL) offline -- blood --db $(TOOL_OFFLINE_DB) --frozen build oracle.main -o artifacts/tools/oracle-offline
	sha256sum $(TOOL) artifacts/tools/oracle-offline
	cmp $(TOOL) artifacts/tools/oracle-offline

ert-smoke: $(TOOL)
	$(TOOL) ert --root $(ROOT) emacs/test/src/eval-tests.el

validate:
	python3 $(TRACKER) --root $(ROOT) validate

g01: oracle-verify oracle-repro oracle-offline ert-smoke validate
