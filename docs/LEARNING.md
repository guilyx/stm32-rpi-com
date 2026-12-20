# Learning notes: stm32-rpi-com

A 2020 side project to learn how two boards talk over a serial line: an STM32F407 (Discovery board, CubeMX + HAL) sends, a Raspberry Pi (Python + pyserial) listens. After reading this you should be able to work out a timer period and a baud-rate error from the clock tree, explain why interrupts only raise flags, and write a receiver that copes with bytes arriving in any chunk size.

## Concept map

```mermaid
flowchart LR
  CLK[Clock tree<br/>HSI → PLL → 25 MHz] --> TIM[TIM6<br/>prescaler + ARR]
  CLK --> BAUD[USART2 baud<br/>BRR from PCLK1]
  TIM --> IRQ[Interrupt + NVIC<br/>volatile flag]
  IRQ --> LOOP[Main loop<br/>frame_build + transmit]
  LOOP --> WIRE[UART framing<br/>8N1, TRAA…ZZ]
  BAUD --> WIRE
  WIRE --> RX[Pi receiver<br/>pyserial, partial reads]
  RX --> PARSE[Pure parser<br/>resync on corruption]
```

| Concept | Where it lives |
| :--- | :--- |
| Clock tree (HSI 16 MHz → PLL → 25 MHz SYSCLK, APB1 6.25 MHz) | [`main.c` `SystemClock_Config`](../stm32_broadcast/Src/main.c#L168-L206), [`stm32-rpi-com.ioc`](../stm32_broadcast/stm32-rpi-com.ioc) |
| Timer period from prescaler and ARR | [`main.c` `MX_TIM6_Init`](../stm32_broadcast/Src/main.c#L212-L240) |
| Interrupt → flag → main loop | [`HAL_TIM_PeriodElapsedCallback`](../stm32_broadcast/Src/main.c#L154-L162), [`TIM6_DAC_IRQHandler`](../stm32_broadcast/Src/stm32f4xx_it.c#L203), [NVIC priority](../stm32_broadcast/Src/stm32f4xx_hal_msp.c#L98) |
| `volatile` shared state | [`broadcast_due`](../stm32_broadcast/Src/main.c#L56) |
| Debouncing a button without blocking | [`main.c` main loop](../stm32_broadcast/Src/main.c#L132-L145) |
| Frame format (C side) | [`frame.h`](../stm32_broadcast/Inc/frame.h), [`frame.c`](../stm32_broadcast/Src/frame.c) |
| UART settings must match on both ends | [`MX_USART2_UART_Init`](../stm32_broadcast/Src/main.c#L250-L272), [`open_port`](../rpi_reception/uart_reception.py#L24-L37) |
| Stream parsing: partial frames, resync | [`frames.py`](../rpi_reception/frames.py), [`tests/test_frames.py`](../tests/test_frames.py) |

## What the 2020 code got wrong (and this refresh fixed)

Good material: every one of these is a classic.

- **NUL bytes on the wire.** `HAL_UART_Transmit(&huart2, init, sizeof(init), …)` with `init[] = "TR"` sends 3 bytes: `T`, `R`, `\0`. `sizeof` counts the terminator.
- **Reading past a buffer.** `char buffer[10]` was sent with a length of `15`, so 5 bytes of whatever sat next on the stack went out too.
- **Blocking work in an interrupt.** All the `HAL_UART_Transmit` calls ran inside the TIM6 callback. Now the callback sets a `volatile` flag and `main()` does the sending.
- **A button handler that froze the loop.** `do { HAL_Delay(200); } while (pressed)` stalled everything while the button was held.
- **`Error_Handler` returned**, so a failed init carried on with a half-configured chip.
- **Python 2 era receiver.** `ser.read_until("TR")` passed a `str` where pyserial 3 wants `bytes`, and `data[2:2]` is always empty: it never printed anything.

## Flashcards

<details>
<summary><b>Q:</b> TIM6 has <code>Prescaler = 100</code> and <code>Period = 64000 - 1</code>. How often does it fire on this board?</summary>

**A:** Timer clock ÷ (PSC + 1) ÷ (ARR + 1). APB1 runs at 25 MHz ÷ 4 = 6.25 MHz. Because the APB1 prescaler is not 1, timers on APB1 get **2 ×** that: 12.5 MHz (the `.ioc` says `APB1TimFreq_Value=12500000`).
12 500 000 ÷ 101 ÷ 64 000 ≈ **1.93 Hz**, one frame every ~0.52 s. Note `Prescaler = 100` divides by 101, not 100: an off-by-one that is easy to miss.
</details>

<details>
<summary><b>Q:</b> Why does the timer interrupt only set <code>broadcast_due = 1</code> instead of sending the frame?</summary>

**A:** `HAL_UART_Transmit` busy-waits until every byte has left (11 bytes at 115200 baud ≈ 1 ms). Inside an ISR that blocks every interrupt of equal or lower priority for that long. Here TIM6 and SysTick both have priority 0 (`stm32f4xx_hal_msp.c` line 98, `TICK_INT_PRIORITY 0`), so SysTick cannot preempt it and `HAL_GetTick()` stops advancing: the UART timeout can never fire. Flag in the ISR, work in the loop.
</details>

<details>
<summary><b>Q:</b> What does <code>volatile</code> on <code>broadcast_due</code> actually do? What does it <em>not</em> do?</summary>

**A:** It tells the compiler every read and write must really happen in memory, so the `while (1)` loop re-reads the flag instead of hoisting it into a register once. It does **not** make read-modify-write atomic and does not order other memory accesses. A single-byte store is atomic on Cortex-M, which is why a `uint8_t` flag is enough here; a counter incremented from both sides would not be.
</details>

<details>
<summary><b>Q:</b> Spot the bug: <code>unsigned char end[] = "ZZ"; HAL_UART_Transmit(&huart2, end, sizeof(end), 1000);</code></summary>

**A:** `sizeof(end)` is 3, so a `\0` byte follows `ZZ` on the wire. For strings, send `sizeof(x) - 1` or `strlen(x)`. The original firmware did this for every marker; `test_old_firmware_nul_bytes_are_rejected` in `tests/test_frames.py` keeps the receiver honest about it.
</details>

<details>
<summary><b>Q:</b> What does "115200 8N1" mean, and how long is one byte on the wire?</summary>

**A:** 115 200 bits per second, 8 data bits, No parity, 1 stop bit. Each byte is framed by a start bit and a stop bit: 10 bits per byte, so ≈ 11 520 bytes/s, about 87 µs per byte. One 11-byte frame takes ~0.95 ms.
</details>

<details>
<summary><b>Q:</b> PCLK1 is 6.25 MHz. What baud rate does USART2 really run at when you ask for 115200?</summary>

**A:** With 16× oversampling, USARTDIV = 6 250 000 ÷ (16 × 115 200) ≈ 3.391. BRR stores it as mantissa 3 and fraction 6/16 → 3.375. Real rate = 6 250 000 ÷ (16 × 3.375) ≈ **115 741 baud**, +0.47 %. UART tolerates roughly ±2–3 % total mismatch between both ends, so this is fine. A slow PCLK makes this error grow: worth checking whenever you lower a clock.
</details>

<details>
<summary><b>Q:</b> Why is <code>parse()</code> in <code>frames.py</code> a pure function, separate from the serial port?</summary>

**A:** `ser.read()` returns whatever bytes happen to have arrived: half a frame, three frames, noise. A pure `bytes → (values, rest, errors)` function can be tested with every split point (`test_partial_frame_is_kept_until_complete` tries all 10) without hardware. `FrameReader` just carries `rest` over to the next chunk.
</details>

<details>
<summary><b>Q:</b> The bytes <code>TRAA00TRAA0085ZZ</code> arrive. What does the parser return, and why?</summary>

**A:** `[85]` plus the error "frame without footer dropped". It finds a header, then sees a **new header before any footer**, so the first frame was cut on the wire; it resyncs at the second `TRAA`. Without that rule it would read `00TRAA0085` as one payload.
</details>

<details>
<summary><b>Q:</b> What breaks if the receiver kept unfinished bytes forever while waiting for a footer?</summary>

**A:** One lost `ZZ` would make the buffer grow without bound and swallow every later frame. `parse()` gives up once the bytes after a header exceed the longest legal frame (`MAX_FRAME`, 16 bytes) and resyncs. See `test_overlong_frame_without_footer_is_not_kept_forever`.
</details>

<details>
<summary><b>Q:</b> Why does the parser keep a trailing <code>b"TR"</code> but throw away a trailing <code>b"xx"</code>?</summary>

**A:** `TR` might be the first half of the next `TRAA` header, split across two reads. `_header_prefix_len()` keeps the longest tail that is a prefix of the header and discards the rest as noise. Same idea as the KMP failure function, applied only to the end of the buffer.
</details>

<details>
<summary><b>Q:</b> How does the button code debounce without <code>HAL_Delay</code>?</summary>

**A:** It remembers the last raw reading and when it changed (`HAL_GetTick()`). Only once a new level has been stable for `BUTTON_DEBOUNCE_MS` (20 ms) does it become the accepted state, and only the low → high edge toggles PD14. The loop never waits, so frames keep flowing while you hold the button.
</details>

<details>
<summary><b>Q:</b> Registers vs HAL: what does <code>HAL_GPIO_TogglePin(GPIOD, GPIO_PIN_15)</code> boil down to?</summary>

**A:** Read `GPIOD->ODR`, then write the BSRR register: set bits for pins that are low, reset bits for pins that are high. BSRR writes are atomic per pin, which is why HAL uses it instead of `ODR ^= pin` (a read-modify-write an interrupt could split). Look at `HAL_GPIO_TogglePin` in `Drivers/STM32F4xx_HAL_Driver/Src/stm32f4xx_hal_gpio.c`.
</details>

<details>
<summary><b>Q:</b> Which serial device should the Pi open, and what usually goes wrong?</summary>

**A:** `/dev/serial0`, a symlink to whichever UART is on GPIO14/15 for that Pi model. Usual failures: the UART is not enabled, the Linux login console is still attached to it (your script and `getty` fight over the bytes), or the port is the "mini UART" whose baud rate follows the VPU core clock. The original script hard-coded `/dev/ttyS0`; now it is `--port`, default `/dev/serial0`.
</details>

<details>
<summary><b>Q:</b> <i>Embedded interview:</i> your UART RX interrupt fires per byte. How do you get bytes to the main loop safely?</summary>

**A:** A single-producer / single-consumer **ring buffer**: the ISR writes `buf[head]` then advances `head`; the main loop reads `buf[tail]` then advances `tail`. Indices are `volatile`, each side writes only its own index, size is a power of two so wrap-around is a mask. Full when `head + 1 == tail` (drop or count the overrun). This project transmits only, so it has no RX path yet: see exercise 4.
</details>

<details>
<summary><b>Q:</b> <i>Embedded interview:</i> how would you detect a corrupted byte inside a frame, not just a missing marker?</summary>

**A:** The current format cannot: `TRAA0086ZZ` with one flipped bit is still valid. Add a checksum (XOR or sum of payload bytes) or a CRC-8/CRC-16 before the footer, and/or turn on UART parity (`UART_PARITY_EVEN` on the STM32, `PARITY_EVEN` in pyserial). Parity catches single-bit errors per byte; a CRC catches burst errors per frame.
</details>

<details>
<summary><b>Q:</b> <i>Classic problem:</i> why not just use <code>ser.readline()</code> on the Pi?</summary>

**A:** It works while the link is clean, because frames end in `\n`. But it still returns partial lines on timeout, keeps noise glued to the next frame, and ties the protocol to a delimiter that could appear in binary payloads. Length- or marker-based framing with an explicit resync rule is the general solution (see also COBS and SLIP).
</details>

## Try it yourself

1. **Send a counter.** Replace `BROADCAST_VALUE` with a value that increments each frame. On the Pi, print a warning when a number is skipped.
   <details><summary>Hint</summary>A `static uint32_t` in `main()` is enough; only the main loop touches it, so it needs no `volatile`.</details>
2. **Change the rate to exactly 2 Hz.** Pick a new prescaler and ARR for a 12.5 MHz timer clock.
   <details><summary>Hint</summary>12 500 000 ÷ 2 = 6 250 000 counts. PSC = 124 (÷125) leaves 50 000, so ARR = 49 999.</details>
3. **Add a checksum.** Append two hex digits (XOR of the payload bytes) before `ZZ` in `frame.c`, check it in `frames.py`, and add a test for a flipped digit.
   <details><summary>Hint</summary>Update `FRAME_MAX_LEN` and `MAX_FRAME` together, and keep `test_frame.c` passing.</details>
4. **Talk back.** Make the STM32 receive commands from the Pi with `HAL_UART_Receive_IT` one byte at a time into a ring buffer, e.g. `R` to reset the counter.
   <details><summary>Hint</summary>Re-arm `HAL_UART_Receive_IT` at the end of `HAL_UART_RxCpltCallback`, enable `USART2_IRQn` in the NVIC, and add a `USART2_IRQHandler` in `stm32f4xx_it.c`.</details>
5. **Measure it.** Put a logic analyser on PA2 and check the 0.52 s period and the ~87 µs byte time.
   <details><summary>Hint</summary>sigrok / PulseView has a UART decoder: set 115200, 8N1.</details>

## Go deeper

- ST **RM0090**, STM32F405/415, F407/417, F427/437, F429/439 reference manual: RCC (clock tree), basic timers TIM6/7, USART (baud-rate generation and BRR).
- ST **UM1725**, _Description of STM32F4 HAL and low-layer drivers_.
- Joseph Yiu, _The Definitive Guide to ARM Cortex-M3 and Cortex-M4 Processors_ (NVIC, priorities, exception entry).
- Elecia White, _Making Embedded Systems_ (O'Reilly): interrupts, ring buffers, communicating with peripherals.
- pySerial documentation: `serial.Serial` parameters, `in_waiting`, timeouts (pyserial.readthedocs.io).
- Raspberry Pi documentation, "UART configuration" (primary vs mini UART, `/dev/serial0`, disabling the serial console).
