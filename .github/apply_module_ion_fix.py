#!/usr/bin/env python3
"""Module force-load + ION free fix for the old ALPS vendor partition."""
import sys

def patch(path, swaps):
    src = open(path).read()
    for old, new in swaps:
        n = src.count(old)
        if n != 1:
            print(f"FAILED {path}: pattern matched {n} times (need 1):\n{old}")
            sys.exit(1)
        src = src.replace(old, new)
    open(path, "w").write(src)

patch("kernel/module.c", [(
    "\tstruct module *mod;\n\tlong err;\n\tchar *after_dashes;\n\n"
    "\terr = module_sig_check(info, flags);\n",
    "\tstruct module *mod;\n\tlong err;\n\tchar *after_dashes;\n\n"
    "\t/* vendor modules were built against the old tree: skip CRC/vermagic */\n"
    "\tflags |= MODULE_INIT_IGNORE_MODVERSIONS;\n"
    "\tflags |= MODULE_INIT_IGNORE_VERMAGIC;\n\n"
    "\terr = module_sig_check(info, flags);\n",
)])

patch("drivers/staging/android/ion/ion-ioctl.c", [(
    "\tif (handle->user_ref_count == 0) {\n"
    '\t\tWARN(1, "%s: User does not have access!\\n", __func__);\n'
    "\t\treturn;\n\t}\n",
    "\tif (handle->user_ref_count == 0) {\n"
    "\t\t/* vendor HAL frees handles it never got via ioctl: old behaviour */\n"
    "\t\tion_handle_put_nolock(handle);\n"
    "\t\treturn;\n\t}\n",
)])
print("module + ion fixes applied")
