/* XIAO ESP32-C6 antenna switch (FM8625H): selects the onboard ceramic antenna
 * or the external u.FL connector for the 2.4 GHz receive path. */
#pragma once
#include <stdbool.h>

void antenna_init(void);
/* Handles ANT?, ANT INTERNAL and ANT EXTERNAL. Returns true if the line was consumed. */
bool antenna_command(const char *line);
