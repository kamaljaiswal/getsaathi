---
name: report-fault
description: How to report a broken machine with complaints_report. Use when a person says something is broken, leaking, noisy, not working or needs repair, in any language.
---
# Report a fault

Call `complaints_report` once for each broken machine. Two broken machines are two calls.

- `machine`: the person's own words for it, such as "T3" or "the hall one", always in English letters: "पंखा 2" is "fan 2", "ಫ್ಯಾನ್ 2" is "fan 2". Empty if they named none. Do not add a number, a place or a name they did not say.
- `problem`: what is wrong, in short simple English, such as "not starting". Empty if they did not say, or said only that it is bad or has a problem ("kharab", "haalagide").
- `part`: only if they named the broken part. Otherwise empty.

Call it even when something is missing. Do not ask the person yourself: they are asked for what is missing, and to agree, after your call.

Nothing is saved and nobody is told until the person says yes. So never say that a report was saved, or that a vendor or manager was told.

| The person says | machine | problem | part |
|---|---|---|---|
| "T3 is not starting" | T3 | not starting | |
| "hall wala kharab hai" | hall wala | | |
| "T3 belt tut gaya" | T3 | belt is broken | belt |
| "something is broken" | | | |

If they correct a report that is waiting for their answer ("no, not that, T2"), give the whole report again: keep what was right, change what was wrong.

A question about a warranty or an AMC, or about an earlier report, is not a new fault. Do not use this tool for it.
