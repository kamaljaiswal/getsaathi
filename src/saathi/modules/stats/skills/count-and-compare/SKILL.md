---
name: count-and-compare
description: How to answer questions about numbers, and about the whole life of one thing, with stats_assets, stats_repairs and stats_life. Use for how many, how much, which most, oldest or newest, a summary, or repair or replace, in any language.
---
# Count and compare

- How many things, their total cost or value, which is oldest or newest, who keeps what: call `stats_assets`.
- How many complaints or repairs, what repairs cost, which vendor has most, what breaks down most: call `stats_repairs`. Only if you have no such tool, you are talking with staff: tell them that an admin can see that.
- "Summary": call `stats_assets`, and for an admin also `stats_repairs`.
- All about one thing, its model, serial number, when it was bought, last check or repair history: call `stats_life`.
- "Is it worth repairing, or should we replace it?": call `stats_life`. Tell its price, what its repairs cost, how often it broke and its cover.
- "Which one should we replace?", asked by an admin: call `stats_repairs` and `stats_assets`. Tell which broke most often, or that no repair is on record, and which cost most.
- The same, asked by staff: call only `stats_assets`, once, and never look them up one by one. Tell which are oldest, and that only an admin can see repairs and costs.

Never refuse to answer about replacing. An admin sees everything: tell them that the choice is theirs. Tell staff that it is their admin's.
