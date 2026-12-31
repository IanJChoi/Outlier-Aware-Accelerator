VERILATOR ?= verilator
JOBS ?= 6
TRACE ?= 0
CONFIG ?= 1-2-8-32
ROOT := build/trace$(TRACE)
INC := $(shell $(VERILATOR) --getenv VERILATOR_ROOT)/include
RTL := $(wildcard rtl/*.sv)
TOP := Vdot_product
FLAGS := -Wall --assert --top-module dot_product
MATRIX := $(foreach b,0 1,$(foreach p,1 2 4 8,$(foreach d,2 4 8 16 32,$(foreach g,16 32 64 128,$b-$p-$d-$g))))
RUNTIME := $(ROOT)/verilated.o $(ROOT)/verilated_threads.o
ifeq ($(TRACE),1)
FLAGS += --trace
RUNTIME += $(ROOT)/verilated_vcd_c.o
endif

.PHONY: test matrix one lint clean
test:
	+@$(MAKE) --no-print-directory -j$(JOBS) matrix
matrix: $(addprefix run-,$(MATRIX))
	@echo "PASS $(words $(MATRIX)) configurations"
one: run-$(CONFIG)
lint:
	$(VERILATOR) $(FLAGS) --lint-only $(RTL)
clean:
	rm -rf build/trace0 build/trace1

# One model per compile-time configuration. Share only Verilator runtime objects.
$(ROOT)/%.o: $(INC)/%.cpp Makefile
	@mkdir -p $(@D)
	@$(CXX) -std=c++17 -O1 -pthread -I$(INC) -I$(INC)/vltstd -DVM_TRACE=$(TRACE) -DVM_TRACE_VCD=$(TRACE) -c $< -o $@

.PRECIOUS: $(ROOT)/%/$(TOP)__ALL.a $(ROOT)/%/$(TOP) $(ROOT)/%.o
$(ROOT)/%/$(TOP)__ALL.a: $(RTL)
	@mkdir -p $(@D)
	@set -- $(subst -, ,$*); $(VERILATOR) $(FLAGS) --cc --exe --Mdir $(@D) \
		-GBYPASS=$$1 -GNUM_INT8_MACS=$$2 -GFIFO_DEPTH=$$3 -GGROUP_SIZE=$$4 \
		$(RTL) $(abspath tb/test.cpp) > $(@D)/verilator.log
	+@$(MAKE) -s -C $(@D) -f $(TOP).mk OPT_FAST=-O0 OBJCACHE= $(TOP)__ALL.a

$(ROOT)/%/$(TOP): $(ROOT)/%/$(TOP)__ALL.a tb/test.cpp $(RUNTIME)
	+@$(MAKE) -s -C $(@D) -f $(TOP).mk OPT_FAST=-O0 OBJCACHE= VM_GLOBAL_FAST= \
		VM_GLOBAL_SLOW= VM_USER_LDLIBS="$(abspath $(RUNTIME))" $(TOP)

run-%: $(ROOT)/%/$(TOP)
	@cd $(ROOT)/$* && ./$(TOP) $(subst -, ,$*)

.PHONY: traces sweep
traces:
	python3 scripts/generate_traces.py

sweep: traces
	+@$(MAKE) --no-print-directory -j$(JOBS) TRACE=0 matrix
	python3 scripts/sweep.py --jobs $(JOBS)

.PHONY: plots
plots:
	python3 scripts/plot_figures.py
