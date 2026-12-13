#!/usr/bin/env python3
"""Make the 4.9.337 ram_console driver tolerate the old ALPS bootloader."""
import sys

F = "drivers/misc/mediatek/ram_console/mtk_ram_console.c"
src = open(F).read()

SWAPS = [
    (
        '\tpr_err("ram_console: FATAL:%s\\n", str);\n\tBUG();\n',
        '\tpr_err("ram_console: FATAL:%s (ignored, old-bootloader tolerant)\\n", str);\n',
    ),
    (
        "\t\tram_console_parse_memory_info(&sram, &memory_info_data);\n"
        "\t\tif (sram.def_type == RAM_CONSOLE_DEF_SRAM) {\n",
        "\t\tif (sram.def_type == RAM_CONSOLE_DEF_SRAM ||\n"
        "\t\t    sram.def_type == RAM_CONSOLE_DEF_DRAM)\n"
        "\t\t\tram_console_parse_memory_info(&sram, &memory_info_data);\n"
        "\t\tif (memory_info_data.magic1 != MEM_MAGIC1)\n"
        "\t\t\t/* old bootloader: no memory_info; use DT-reserved minirdump window */\n"
        "\t\t\tmrdump_mini_set_addr_size(0x47d70000, 0x10000);\n"
        "\t\tif (sram.def_type == RAM_CONSOLE_DEF_SRAM) {\n",
    ),
    (
        '\t\t\tpr_err("ram_console: unknown def type:%d\\n",\n'
        "\t\t\t\t\tsram.def_type);\n"
        '\t\t\tram_console_fatal("unknown def type");\n'
        "\t\t\treturn -ENODEV;\n",
        '\t\t\tpr_err("ram_console: unknown def type:%d, using legacy SRAM\\n",\n'
        "\t\t\t\t\tsram.def_type);\n"
        "\t\t\tstart = 0x0010DC00;\n"
        "\t\t\tsize  = 0x800;\n"
        "\t\t\tbufp = ioremap_wc(start, size);\n",
    ),
]

for old, new in SWAPS:
    n = src.count(old)
    if n != 1:
        print(f"FAILED: pattern matched {n} times (need exactly 1):\n{old}")
        sys.exit(1)
    src = src.replace(old, new)

open(F, "w").write(src)
print("ram_console fix applied (3 edits)")
