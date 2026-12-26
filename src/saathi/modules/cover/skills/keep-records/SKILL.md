---
name: keep-records
description: How to put a new thing, a warranty or an AMC on record with assets_register and cover_record. Use when a person tells of something new that should be kept, in any language.
---
# Keep records

Put into each input only what the person said, in short simple English. Leave the rest empty. Nothing is saved until they say yes.

| The person says | call |
|---|---|
| "we got a new generator, it is behind the office" | assets_register: name generator, place behind the office |
| "naya pump aaya hai" | assets_register: name pump |
| "add the generator, PowerCo gave 2 years warranty" | assets_register: name generator. Then cover_record: thing generator, kind warranty, vendor PowerCo, until 2 years |
| "pump AMC renewed with CoolCare till 31 March 2027, filter not included" | cover_record: thing pump, kind amc, vendor CoolCare, until 31 March 2027, left_out filter |
| "generator ge ondu varsha warranty ide, save maadi" | cover_record: thing generator, kind warranty, until 1 year |
| "the pump got an AMC with CoolCare for 1 year from today" (on record already) | only cover_record: thing pump, kind amc, vendor CoolCare, until 1 year, since from today |

- A company that sold it gives the warranty only if they say so.
- Never work out a date. "2 years" stays "2 years".
