LOCAL_CL65 := .tools/cc65/bin/cl65
CL65 ?= $(if $(wildcard $(LOCAL_CL65)),$(LOCAL_CL65),cl65)
X64SC ?= $(shell command -v x64sc 2>/dev/null || command -v x64 2>/dev/null)
BUILD := build
PRG := $(BUILD)/abadia_poc.prg

.PHONY: all run inspect test clean doctor d64
all: $(PRG)
$(PRG): src/main.c
	mkdir -p $(BUILD)
	$(CL65) -Oirs -t c64 -o $(PRG) src/main.c
run: $(PRG)
	$(X64SC) -autostart $(PRG)
inspect:
	.venv/bin/python tools/dsk_inspect.py originals/abadia64.dsk --json build/dsk_report.json
test:
	.venv/bin/python -m pytest
doctor:
	./scripts/doctor.sh
d64: $(PRG)
	./scripts/package-d64.sh
clean:
	rm -rf $(BUILD)/*
	touch $(BUILD)/.gitkeep
