# Top-level shortcuts. CI runs the same targets.
PY ?= python3
HOST_CC ?= gcc

.PHONY: all firmware test test-c test-py lint clean

all: firmware test

firmware:            ## cross-compile + link the STM32 image (needs arm-none-eabi-gcc)
	$(MAKE) -C stm32_broadcast

test: test-c test-py

test-c:              ## frame builder, compiled for the host
	@mkdir -p build
	$(HOST_CC) -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined \
		-Istm32_broadcast/Inc stm32_broadcast/Src/frame.c tests/c/test_frame.c -o build/test_frame
	./build/test_frame

test-py:             ## frame parser + receiver over a pty
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

clean:
	rm -rf build
	$(MAKE) -C stm32_broadcast clean
