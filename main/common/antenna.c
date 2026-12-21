#include "antenna.h"
#include "sdkconfig.h"

#if CONFIG_ESP_SDR_ANTENNA_SWITCH
#include <string.h>
#include "driver/gpio.h"
#include "burst_serial.h"

static bool ready;
static bool external;

static void reply(const char *s) { (void)burst_serial_send(s, strlen(s)); }

void antenna_init(void) {
    const gpio_config_t config = {
        .pin_bit_mask = (1ULL << CONFIG_ESP_SDR_ANTENNA_SWITCH_ENABLE_PIN) |
                        (1ULL << CONFIG_ESP_SDR_ANTENNA_SELECT_PIN),
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    if (gpio_config(&config) != ESP_OK) return;
    /* FM8625H on the Seeed Studio XIAO ESP32-C6: GPIO3 is the active-low
     * switch supply (P-FET), GPIO14 the port select (low = onboard ceramic,
     * high = external u.FL). Default to the onboard antenna. */
    if (gpio_set_level((gpio_num_t)CONFIG_ESP_SDR_ANTENNA_SWITCH_ENABLE_PIN, 0) != ESP_OK ||
        gpio_set_level((gpio_num_t)CONFIG_ESP_SDR_ANTENNA_SELECT_PIN, 0) != ESP_OK) return;
    external = false;
    ready = true;
}

bool antenna_command(const char *line) {
    if (strcmp(line, "ANT?") && strncmp(line, "ANT ", 4)) return false;
    if (!ready) {
        reply("ERR antenna_unavailable\n");
        return true;
    }
    if (!strcmp(line, "ANT?")) {
        reply(external ? "ANT EXTERNAL\n" : "ANT INTERNAL\n");
        return true;
    }
    const char *value = line + 4;
    if (strcmp(value, "INTERNAL") && strcmp(value, "EXTERNAL")) {
        reply("ERR antenna_args\n");
        return true;
    }
    const bool want_external = !strcmp(value, "EXTERNAL");
    if (gpio_set_level((gpio_num_t)CONFIG_ESP_SDR_ANTENNA_SELECT_PIN, want_external ? 1 : 0) != ESP_OK) {
        reply("ERR antenna_io\n");
        return true;
    }
    external = want_external;
    reply("OK\n");
    return true;
}

#else
void antenna_init(void) {}
bool antenna_command(const char *line) { (void)line; return false; }
#endif
