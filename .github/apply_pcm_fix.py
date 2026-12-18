F = "sound/core/pcm_native.c"
s = open(F).read()
old = ("\t\tmemset(runtime->dma_area, 0, runtime->dma_bytes);\n")
new = ("\t\t/* MTK: dma_area may be Device-mapped SRAM; plain memset uses DC ZVA and faults. */\n"
       "\t\tmemset_io((void __iomem *)runtime->dma_area, 0, runtime->dma_bytes);\n")
assert s.count(old) == 1, "pattern not found"
open(F, "w").write(s.replace(old, new))
print("pcm_native.c patched (memset_io)")
