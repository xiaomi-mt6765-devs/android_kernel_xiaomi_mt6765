#!/usr/bin/env python3
"""Silence MTK RT-throttle debug spam (printk_deferred storm in dmesg/logd)."""
import sys
p = "kernel/sched/rt_ext.c"
s = open(p).read()
old = ("static inline void print_rt_throttle_info(int cpu, struct rt_rq *rt_rq,\n"
       "\t\t\t\t\tu64 runtime_pre, u64 runtime)\n{\n")
new = old + "\t/* quiet: MTK debug print floods dmesg when RT throttling happens */\n\treturn;\n"
if s.count(old) != 1:
    print("FAILED: pattern matched", s.count(old), "times"); sys.exit(1)
open(p, "w").write(s.replace(old, new))
print("rt throttle spam silenced")
