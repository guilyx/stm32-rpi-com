# stm32-rpi-com

An STM32F4 board talks to a Raspberry Pi over UART. The STM32 sends a small framed value twice a second; the Pi reads the stream, finds the frames and prints the values.

[![CI](https://github.com/guilyx/stm32-rpi-com/actions/workflows/ci.yml/badge.svg)](https://github.com/guilyx/stm32-rpi-com/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-8b95f0?style=flat)](LICENSE)
![C](https://img.shields.io/badge/firmware-C%20%2B%20STM32%20HAL-8b95f0?style=flat)
![Python](https://img.shields.io/badge/receiver-Python%203.12-8b95f0?style=flat)

![The Raspberry Pi receiver reading frames from a simulated STM32 on a pseudo-terminal, skipping noise and a frame with a lost footer](docs/receiver.png)

_A real run of the receiver against [`simulate.py`](rpi_reception/simulate.py), a fake STM32 on a pseudo-terminal. No board needed._

## Learn from this project

A small, complete embedded link: clocks and timers on the MCU, an interrupt that hands work to the main loop, a byte-level wire format, and a receiver that survives partial and corrupted reads. Flashcards and exercises in **[docs/LEARNING.md](docs/LEARNING.md)**.

## How it works

```
STM32F407 (Discovery)                              Raspberry Pi
TIM6 IRQ ~1.93 Hz ──> flag ──> main loop           uart_reception.py
                               frame_build()         FrameReader.feed(chunk)
                               USART2 TX (PA2) ───>  RX (GPIO15)  /dev/serial0
                                  115200 8N1         parse() ──> values
```

One frame on the wire:

```
T R A A 0 0 8 5 Z Z \n      header "TRAA", 1–10 ASCII digits, footer "ZZ", newline
```

## Wiring

| STM32F4 Discovery | Raspberry Pi |
| :--- | :--- |
| PA2 (USART2 TX) | GPIO15 / pin 10 (RXD) |
| PA3 (USART2 RX) | GPIO14 / pin 8 (TXD) |
| GND | GND (pin 6) |

Both sides are 3.3 V logic. On the Pi, enable the UART and turn off the serial login console (`raspi-config` → Interface Options → Serial Port).

## Quick start

**Receiver (on the Pi, or any Linux box with a USB-serial adapter):**

```bash
pip install -r rpi_reception/requirements.txt
cd rpi_reception
python uart_reception.py                    # /dev/serial0 @ 115200 8N1
python uart_reception.py --port /dev/ttyUSB0
```

**Try it without hardware:**

```bash
python rpi_reception/simulate.py &           # prints a /dev/pts/N path
python rpi_reception/uart_reception.py --port /dev/pts/N --count 5
```

**Firmware:**

```bash
sudo apt-get install gcc-arm-none-eabi libnewlib-arm-none-eabi
make firmware        # -> stm32_broadcast/build/stm32_broadcast.{elf,bin}
```

Flash the `.bin` with `st-flash write stm32_broadcast/build/stm32_broadcast.bin 0x08000000` or STM32CubeProgrammer. The original project was generated with STM32CubeMX (`stm32-rpi-com.ioc`) and built with Keil; the Makefile is new.

## Commands

| Command | What it does |
| :--- | :--- |
| `make firmware` | Cross-compile and link the STM32 image (HAL and CMSIS are vendored) |
| `make test-c` | Host test of the C frame builder (gcc, ASan + UBSan) |
| `make test-py` | pytest: parser cases + receiver over a real pseudo-terminal |
| `make lint` | ruff check + ruff format --check |

CI runs all four on every push and PR.

## Project structure

```
stm32_broadcast/   STM32CubeMX project (F407VG): Src/main.c, Src/frame.c, vendored HAL/CMSIS
rpi_reception/     frames.py (pure parser), uart_reception.py (serial I/O), simulate.py
tests/             pytest for the receiver, tests/c for the frame builder
docs/              LEARNING.md, screenshot
```

## License

MIT. Vendored ST HAL/CMSIS files keep their own BSD-3-Clause / Apache-2.0 headers.
