#!/usr/bin/env python3
"""Guard the single-CPU boot fallback and the independent SMP acceptance gate."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / "kernel/core/koronos.cpp").read_text(encoding="utf-8")
smp = (ROOT / "kernel/core/smp.cpp").read_text(encoding="utf-8")

assert "preempt_rc == 0 && f->logical_cpus > 1u" in source
assert "smp_rc = 0;" in source
assert "skipped: one logical CPU reported; continuing uniprocessor boot" in source
assert "BSP dispatch; AP overlap gate is separate" in source
assert "if (preempt_rc == 0 && smp_rc == 0)" in source
assert "while (state.ap_saw_bsp < round" in smp
assert "state.overlap_samples = state.ap_saw_bsp;" in smp
assert "state.ap_round < round" not in smp
print("single-CPU boot remains available; SMP validation runs only when multiple CPUs are reported")
