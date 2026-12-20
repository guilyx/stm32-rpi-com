# Build the STM32F407 broadcaster with arm-none-eabi-gcc.
#   make          -> build/stm32_broadcast.elf (+ .bin, size report)
#   make clean
# Everything it needs (HAL, CMSIS, startup, linker script) is vendored here.

TARGET  := stm32_broadcast
BUILD   := build
PREFIX  ?= arm-none-eabi-
CC      := $(PREFIX)gcc
OBJCOPY := $(PREFIX)objcopy
SIZE    := $(PREFIX)size

MCU     := -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
DEFS    := -DUSE_HAL_DRIVER -DSTM32F407xx
INCS    := -IInc \
           -IDrivers/STM32F4xx_HAL_Driver/Inc \
           -IDrivers/STM32F4xx_HAL_Driver/Inc/Legacy \
           -IDrivers/CMSIS/Device/ST/STM32F4xx/Include \
           -IDrivers/CMSIS/Include

# Our own code is held to -Werror; ST/CubeMX-generated support code is only -Wall.
APP_SRC := Src/main.c Src/frame.c Src/stm32f4xx_it.c Src/stm32f4xx_hal_msp.c
HAL_SRC := Src/syscalls.c Src/system_stm32f4xx.c $(wildcard Drivers/STM32F4xx_HAL_Driver/Src/*.c)
ASM_SRC := startup/startup_stm32f407xx.s

CFLAGS  := $(MCU) $(DEFS) $(INCS) -Os -g -Wall -ffunction-sections -fdata-sections -std=gnu11
LDFLAGS := $(MCU) -TSTM32F407VGTx_FLASH.ld -specs=nano.specs -specs=nosys.specs \
           -Wl,--gc-sections -Wl,-Map=$(BUILD)/$(TARGET).map -Wl,--print-memory-usage

APP_OBJ := $(patsubst %.c,$(BUILD)/%.o,$(APP_SRC))
HAL_OBJ := $(patsubst %.c,$(BUILD)/%.o,$(HAL_SRC))
ASM_OBJ := $(patsubst %.s,$(BUILD)/%.o,$(ASM_SRC))

all: $(BUILD)/$(TARGET).bin

$(BUILD)/$(TARGET).elf: $(APP_OBJ) $(HAL_OBJ) $(ASM_OBJ)
	$(CC) $^ $(LDFLAGS) -o $@
	$(SIZE) $@

$(BUILD)/$(TARGET).bin: $(BUILD)/$(TARGET).elf
	$(OBJCOPY) -O binary $< $@

$(APP_OBJ): $(BUILD)/%.o: %.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -Wextra -Werror -Wno-unused-parameter -c $< -o $@

$(HAL_OBJ): $(BUILD)/%.o: %.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

$(ASM_OBJ): $(BUILD)/%.o: %.s
	@mkdir -p $(dir $@)
	$(CC) $(MCU) -c $< -o $@

clean:
	rm -rf $(BUILD)

.PHONY: all clean
