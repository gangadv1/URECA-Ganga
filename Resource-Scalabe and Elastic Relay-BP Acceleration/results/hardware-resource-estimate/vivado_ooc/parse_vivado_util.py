#!/usr/bin/env python3
"""Collect LUT/FF/BRAM/DSP from Vivado utilization_*.rpt files into CSV.
NOT yet tested against a real Vivado report (none was available when written);
check the first run by eye against the .rpt file."""
import re, sys, glob, os
root = sys.argv[1] if len(sys.argv) > 1 else "."
pats = {"LUT": r"\|\s*(?:CLB|Slice) LUTs\*?\s*\|\s*(\d+)",
        "FF": r"\|\s*(?:CLB|Slice) Registers\s*\|\s*(\d+)",
        "BRAM36": r"\|\s*Block RAM Tile\s*\|\s*([\d.]+)",
        "URAM": r"\|\s*URAM\s*\|\s*(\d+)",
        "DSP": r"\|\s*DSPs\s*\|\s*(\d+)"}
print("run,stage," + ",".join(pats))
for rpt in sorted(glob.glob(os.path.join(root, "*", "utilization_*.rpt"))):
    if "_hier" in rpt: continue
    t = open(rpt).read()
    vals = []
    for k, p in pats.items():
        m = re.search(p, t)
        vals.append(m.group(1) if m else "NA")
    run = os.path.basename(os.path.dirname(rpt))
    stage = os.path.basename(rpt).replace("utilization_", "").replace(".rpt", "")
    print(f"{run},{stage}," + ",".join(vals))
