#!/usr/bin/env python3
"""Enable pstore/ramoops (console-ramoops) on the old ALPS bootloader.
Run AFTER apply_ramconsole_fix.py."""
import sys

F = "drivers/misc/mediatek/ram_console/mtk_ram_console.c"
src = open(F).read()

old = (
    "\t\tif (memory_info_data.magic1 != MEM_MAGIC1)\n"
    "\t\t\t/* old bootloader: no memory_info; use DT-reserved minirdump window */\n"
    "\t\t\tmrdump_mini_set_addr_size(0x47d70000, 0x10000);\n"
)
new = (
    "\t\tif (memory_info_data.magic1 != MEM_MAGIC1) {\n"
    "\t\t\t/* old bootloader: no memory_info; use DT-reserved windows */\n"
    "\t\t\tmrdump_mini_set_addr_size(0x47d70000, 0x10000);\n"
    "\t\t\tpstore_set_addr_size(0x47c90000, 0xe0000, 0x40000, 0x10000);\n"
    "\t\t}\n"
)
n = src.count(old)
if n != 1:
    print(f"FAILED: pattern matched {n} times (need 1). Did apply_ramconsole_fix.py run first?")
    sys.exit(1)
open(F, "w").write(src.replace(old, new))
print("pstore window fix applied")
