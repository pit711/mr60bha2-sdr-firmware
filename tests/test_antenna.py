"""Host test for the XIAO ESP32-C6 antenna switch module with GPIO stubs."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

GPIO_HEADER = '''#pragma once
#include <stdint.h>
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_FAIL -1
typedef int gpio_num_t;
typedef enum { GPIO_MODE_OUTPUT = 1 } gpio_mode_t;
typedef enum { GPIO_PULLUP_DISABLE = 0 } gpio_pullup_t;
typedef enum { GPIO_PULLDOWN_DISABLE = 0 } gpio_pulldown_t;
typedef enum { GPIO_INTR_DISABLE = 0 } gpio_int_type_t;
typedef struct {
    uint64_t pin_bit_mask;
    gpio_mode_t mode;
    gpio_pullup_t pull_up_en;
    gpio_pulldown_t pull_down_en;
    gpio_int_type_t intr_type;
} gpio_config_t;
esp_err_t gpio_config(const gpio_config_t *config);
esp_err_t gpio_set_level(gpio_num_t pin, uint32_t level);
'''

CHECK = r'''#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "driver/gpio.h"
#include "antenna.h"

static uint64_t configured_mask;
static int pin_levels[64];
static char response[64];
static int send_calls;
static bool config_fails, level_fails;

esp_err_t gpio_config(const gpio_config_t *config) {
    configured_mask = config->pin_bit_mask;
    assert(config->mode == GPIO_MODE_OUTPUT);
    return config_fails ? ESP_FAIL : ESP_OK;
}
esp_err_t gpio_set_level(gpio_num_t pin, uint32_t level) {
    assert(pin >= 0 && pin < 64);
    if (level_fails) return ESP_FAIL;
    pin_levels[pin] = (int)level;
    return ESP_OK;
}
bool burst_serial_send(const void *data, size_t size) {
    assert(size < sizeof(response));
    memcpy(response, data, size);
    response[size] = '\0';
    send_calls++;
    return true;
}
static void command(const char *line) {
    response[0] = '\0';
    assert(antenna_command(line));
}
int main(void) {
    config_fails = true;
    antenna_init();
    assert(configured_mask == ((1ULL << 3) | (1ULL << 14)));
    command("ANT?");
    assert(!strcmp(response, "ERR antenna_unavailable\n"));
    config_fails = false;
    level_fails = true;
    antenna_init();
    command("ANT EXTERNAL");
    assert(!strcmp(response, "ERR antenna_unavailable\n"));
    level_fails = false;
    antenna_init();
    assert(pin_levels[3] == 0 && pin_levels[14] == 0);
    command("ANT?");
    assert(!strcmp(response, "ANT INTERNAL\n"));
    command("ANT EXTERNAL");
    assert(!strcmp(response, "OK\n") && pin_levels[3] == 0 && pin_levels[14] == 1);
    command("ANT?");
    assert(!strcmp(response, "ANT EXTERNAL\n"));
    command("ANT INTERNAL");
    assert(!strcmp(response, "OK\n") && pin_levels[3] == 0 && pin_levels[14] == 0);
    command("ANT?");
    assert(!strcmp(response, "ANT INTERNAL\n"));
    command("ANT BOTH");
    assert(!strcmp(response, "ERR antenna_args\n") && pin_levels[14] == 0);
    level_fails = true;
    command("ANT EXTERNAL");
    assert(!strcmp(response, "ERR antenna_io\n") && pin_levels[14] == 0);
    level_fails = false;
    command("ANT?");
    assert(!strcmp(response, "ANT INTERNAL\n"));
    response[0] = '\0';
    assert(!antenna_command("ANTENNA?"));
    assert(response[0] == '\0');
    assert(!antenna_command("FREQ 2412"));
    assert(send_calls == 10);
    return 0;
}
'''

DISABLED = r'''#include <assert.h>
#include "antenna.h"
int main(void) {
    antenna_init();
    assert(!antenna_command("ANT?"));
    assert(!antenna_command("ANT EXTERNAL"));
    return 0;
}
'''


class AntennaSwitch(unittest.TestCase):
    @unittest.skipUnless(shutil.which('cc'), 'Host C compiler unavailable')
    def test_antenna_command_and_gpio_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp)
            (temp / 'driver').mkdir()
            (temp / 'driver/gpio.h').write_text(GPIO_HEADER)
            (temp / 'sdkconfig.h').write_text(
                '#define CONFIG_ESP_SDR_ANTENNA_SWITCH 1\n'
                '#define CONFIG_ESP_SDR_ANTENNA_SWITCH_ENABLE_PIN 3\n'
                '#define CONFIG_ESP_SDR_ANTENNA_SELECT_PIN 14\n')
            check = temp / 'check.c'
            check.write_text(CHECK)
            binary = temp / 'check'
            subprocess.run(['cc', '-std=c11', '-I' + str(temp), '-I' + str(ROOT / 'main/common'),
                            str(check), str(ROOT / 'main/common/antenna.c'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

            off = temp / 'off'
            off.mkdir()
            (off / 'sdkconfig.h').write_text('#define CONFIG_ESP_SDR_ANTENNA_SWITCH 0\n')
            check = temp / 'disabled.c'
            check.write_text(DISABLED)
            binary = temp / 'disabled'
            subprocess.run(['cc', '-std=c11', '-I' + str(off), '-I' + str(ROOT / 'main/common'),
                            str(check), str(ROOT / 'main/common/antenna.c'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
