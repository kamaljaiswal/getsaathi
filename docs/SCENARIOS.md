# Scenarios

What people write, who answers, and the exact reply. These are real runs from 26 December 2026, and number 16 from 27 December, on a made-up gym, with the real Sarvam models. A model may word an answer a little differently each time.

**The people:** Suresh is the admin, Ravi is staff, FitWorld and CoolCare are vendors, and since 27 December BikeMitra too.

**Who answers:**

| | What it does |
|---|---|
| Service agent | Faults, repairs, reminders, cancelling |
| Records agent | New assets, warranties, AMCs, renewals, retiring |
| General agent | Questions: status, cover, costs, statistics, guidance |
| Code | A yes or no, danger, everything vendors write, and all saving and sending. No agent can save or send by itself |

Each module brings the know-how for its own tools as a [skill](CONTRACT.md), which the agent reads. A router, a small model, picks the agent. An agent can use only the tools that the person's role allows. Most of this runs in the same way on WhatsApp and in the simulation. In WhatsApp the asset is in bold, lists have points, and "typing" shows for up to 25 seconds while the answer is written. Replies that code writes are in English and are translated on the way out, so scenario 14 shows some before their translation.

**Another kind of place** needs one file and no code. The same agents ran the same kind of talks in a made-up office, where a thing is a "device" and the examples are about laptops:

| | Gym | Office |
|---|---|---|
| "hello" | For example: treadmill 3 is not starting. | For example: laptop 11 is not starting. |
| "where is the helicopter?" | I found no machine called helicopter on record. | I can only help with the devices, repairs, warranties, AMCs, vendors, and guidance for this place. |

## The gaps that matter most

| Gap | Why it matters | How to close it without a form |
|---|---|---|
| Price and bill of a new asset | Costs and statistics are incomplete | Ask for a photo of the bill right after "Added" |
| Who repaired it last | The best vendor for a thing without cover is not suggested | Look at past repairs |
| Photo of a fault | The vendor comes without knowing what is wrong | Keep a photo sent during a report, and pass it on |
| Phone calls know less than the chat | Costs, statistics, guidance and closing a repair work only in the chat | Give the voice agent the same tools |

None of these six is built yet. The rule for each is the same: one question, at the moment the answer is known, and "I do not know" is always accepted.

## 1. A fault that nothing covers, reported by an admin

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Suresh, admin | CCTV camera not working | Service agent: `complaints_report` | CCTV camera: not working. I found no warranty or AMC for it. Shall I note this fault? |
| Suresh, admin | yes | Code | Done. I have noted the fault. No vendor has been told yet. Name one, such as FitWorld or CoolCare, and I will ask them to repair it. |
| Suresh, admin | what did you save? | General agent: `complaints_mine` | CCTV camera: not working. Reported 26 December 2026. No vendor has been told yet. |
| Suresh, admin | who should I call for it? | General agent: `cover_check`, `cover_vendors` | There is no warranty or AMC for the CCTV camera. FitWorld and CoolCare are the vendors on record, but neither covers it. Since it is not covered, you can have Saathi ask any vendor who gets messages. |
| Suresh, admin | ask FitWorld to repair it | Service agent: `complaints_ask` | CCTV camera: not working. It is not under FitWorld's warranty or AMC, so they may charge. FitWorld will get this message: "Hello FitWorld. This is from Pragati Gym. CCTV camera, reception, needs a repair: not working. Which day can you come?" Shall I send it? |
| Suresh, admin | yes | Code | *To FitWorld:* Hello FitWorld. This is from Pragati Gym. CCTV camera, reception, needs a repair: not working. Which day can you come?<br>Done. I have written to FitWorld. |
| Suresh, admin | remind them | Service agent: `complaints_ask` | CCTV camera: not working. It is not under FitWorld's warranty or AMC, so they may charge. FitWorld will get this message: "Hello FitWorld. This is from Pragati Gym. CCTV camera, reception, still needs a repair: not working. Which day can you come?" Shall I send it? |
| Suresh, admin | what is the status of the CCTV camera? | Service agent: `complaints_mine` | CCTV camera: not working. Reported 26 December 2026; FitWorld was told, no day given yet.<br>CCTV camera: not working. It is not under FitWorld's warranty or AMC, so they may charge. FitWorld will get this message: "Hello FitWorld. This is from Pragati Gym. CCTV camera, reception, still needs a repair: not working. Which day can you come?" Shall I send it? |

**What is kept:** The asset, the problem, who reported it and when, and that it is open. No vendor yet, because nobody covers it. The vendor, the visit day, the cost and the closing are added as they happen.

| Missing | What happens now | How to close it |
|---|---|---|
| No photo of the fault | A photo that is not a warranty card gets a request to say it in words | Keep a photo sent during an open report with that report, and pass it to the vendor |
| Who repaired it last, when nothing covers it | Saathi names vendors it can write to, not the one who knows the machine | Look at past repairs too, and name that vendor first |
| How urgent it is | Every report waits in the same way | Ask "Can you still use it?" only when the words do not tell |

## 2. The same fault, reported by staff

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Ravi, staff | CCTV camera not working | Service agent: `complaints_report` | CCTV camera: not working. I found no warranty or AMC for it. Shall I note this fault and tell Suresh? |
| Ravi, staff | yes | Code | Done. I have noted the fault and told Suresh.<br>*To Suresh:* Ravi reported a fault. CCTV camera: not working. I found no warranty or AMC for it. No vendor has been told yet. Name one, such as FitWorld or CoolCare, and I will ask them to repair it. |
| Ravi, staff | what happens now? | General agent: `complaints_mine` | On record, the CCTV camera was reported on 26 December 2026. No vendor has been told yet. |
| Ravi, staff | who is coming? | General agent: `complaints_mine` | No one is coming yet. The record shows the fault was reported on 26 December 2026, but no vendor has been told so far. |
| Ravi, staff | it is still not working | Service agent: `complaints_report` | You already reported this (CCTV camera: not working). Shall I remind Suresh? |
| Ravi, staff | yes | Code | Done. I have reminded Suresh.<br>*To Suresh:* Ravi says that CCTV camera is still not repaired: not working. |

**What is kept:** The same record as for an admin. The admin is told at once.

| Missing | What happens now | How to close it |
|---|---|---|
| What the admin decided | Staff learn it only when a vendor gives a day, or when they ask | Tell the person who reported it as soon as an admin writes to a vendor |

## 3. A fault under warranty, from report to closing

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Ravi, staff | treadmill 3 is not starting | Service agent: `complaints_report` | Treadmill 3: not starting. It is under FitWorld's warranty until 28 June 2027, except the belt. Shall I tell FitWorld? |
| Ravi, staff | yes | Code | *To FitWorld:* Hello FitWorld. This is from Pragati Gym. Treadmill 3, near the door, needs a repair: not starting. Which day can you come?<br>Done. I have told FitWorld.<br>*To Suresh:* Ravi reported a fault. Treadmill 3: not starting. I have told FitWorld. |
| FitWorld, vendor | what is the problem? | Code | Treadmill 3: not starting. It is at Pragati Gym, near the door. Model: RunWell R9. Which day can you come? |
| FitWorld, vendor | where is it? | Code | Treadmill 3: not starting. It is at Pragati Gym, near the door. Model: RunWell R9. Which day can you come? |
| FitWorld, vendor | kal 11 baje aa jaunga | Code | Treadmill 3, Pragati Gym. You will come on Sunday, 27 December at 11 am. Is that right? |
| FitWorld, vendor | yes | Code | Thank you. I have told them.<br>*To Suresh:* FitWorld will come for Treadmill 3 on Sunday, 27 December at 11 am.<br>*To Ravi:* FitWorld will come for Treadmill 3 on Sunday, 27 December at 11 am. |
| Ravi, staff | when is the technician coming? | Service agent: `complaints_mine` | FitWorld will come for Treadmill 3 on Sunday, 27 December at 11 am. |
| FitWorld, vendor | kaam ho gaya | Code | Treadmill 3 at Pragati Gym is repaired. Is that right? |
| FitWorld, vendor | yes | Code | Thank you. I am asking them to check it.<br>*To Ravi:* FitWorld says that Treadmill 3 is repaired. Is it working now? |
| Ravi, staff | yes it is working | Code | Good. I am asking Suresh to close it.<br>*To Suresh:* Ravi says that Treadmill 3 is working. It is under FitWorld's warranty. Did FitWorld charge anything? I will close it after your answer. |
| Suresh, admin | 1500 | Code | Closed: Treadmill 3. FitWorld charged Rs 1,500, though Treadmill 3 is under their warranty or AMC. You may want to ask them why.<br>*To Ravi:* Treadmill 3 is repaired and closed. Thank you. |

**What is kept:** The covering vendor, the visit day and hour, that it works again, the amount, and the closing day.

| Missing | What happens now | How to close it |
|---|---|---|
| What was done and which part was changed | Only the amount is kept | Ask the vendor "What did you repair?" in the message that asks if it is done |
| The vendor's repair bill | Not read in the chat | Accept its photo as the answer to "Did they charge anything?" |

## 4. A vendor names a price, then refuses

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Suresh, admin | hall AC not cooling | Service agent: `complaints_report` | Hall AC: not cooling. It is under CoolCare's AMC until 2 January. Shall I tell CoolCare? |
| Suresh, admin | yes | Code | *To CoolCare:* Hello CoolCare. This is from Pragati Gym. Hall AC, main hall, needs a repair: not cooling. Which day can you come?<br>Done. I have told CoolCare. |
| CoolCare, vendor | visit charge will be 300 | Code | Hall AC at Pragati Gym. You ask Rs 300 for this repair. Is that right? |
| CoolCare, vendor | yes | Code | Thank you. I am asking them.<br>*To Suresh:* CoolCare asks Rs 300 to repair Hall AC (not cooling). They wrote: "visit charge will be 300". Hall AC is under their warranty or AMC, so you may want to ask them why. Do you agree to this price? |
| Suresh, admin | no | Code | Okay. I have told CoolCare.<br>*To CoolCare:* Pragati Gym does not agree to Rs 300 for Hall AC. You can write another price. |
| CoolCare, vendor | we cannot do this repair | Code | Hall AC at Pragati Gym: you cannot do this repair. Shall I tell them so? |
| CoolCare, vendor | yes | Code | Okay. I have told them.<br>*To Suresh:* CoolCare cannot repair Hall AC. They wrote: "we cannot do this repair". Please call them, or somebody else. |
| Suresh, admin | what is happening? | General agent: `complaints_mine`, `cover_due` | Hall AC is not cooling. It was reported on 26 December 2026 and CoolCare refused the repair. CoolCare's AMC for it ends on 2 January 2027. |

**What is kept:** The price and the admin's answer, the refusal, and the vendor's own words in the message to the admin. An agreed price is offered again when the repair is closed.

| Missing | What happens now | How to close it |
|---|---|---|
| Another vendor after a refusal | The admin has to name one | Name the vendors who can be written to, as for a fault without cover |

## 5. Danger

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Ravi, staff | burning smell from treadmill 2 | Service agent: `complaints_report` | Please stop using it, switch it off if that is safe, and keep people away.<br>*To Suresh:* Ravi wrote about a possible danger: "burning smell from treadmill 2". I asked them to stop using it and keep people away. Please check now.<br>Treadmill 2: burning smell. FitWorld's warranty ended on 25 January 2026. I found no warranty or AMC in force for it. Shall I note this fault and tell Suresh? |
| Ravi, staff | is it safe to use? | Code | I cannot say that it is safe. Please stop using it and ask a technician to look at it.<br>Treadmill 2: burning smell. FitWorld's warranty ended on 25 January 2026. I found no warranty or AMC in force for it. Shall I note this fault and tell Suresh? |

**What is kept:** The warning is given before anything else, and an admin is told without waiting for a yes.

| Missing | What happens now | How to close it |
|---|---|---|
| Whether an admin has seen it | Nothing is asked of the admin | Ask the admin "Have you seen this?", and remind once if there is no answer |

## 6. A mistake, corrected and taken back

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Ravi, staff | T3 is not starting | Service agent: `complaints_report` | Treadmill 3: not starting. It is under FitWorld's warranty until 28 June 2027, except the belt. Shall I tell FitWorld? |
| Ravi, staff | T2, not T3 | Service agent: `complaints_report` | Okay, I have changed it.<br>Treadmill 2: not starting. FitWorld's warranty ended on 25 January 2026. I found no warranty or AMC in force for it. Shall I note this fault and tell Suresh? |
| Ravi, staff | yes | Code | Done. I have noted the fault and told Suresh.<br>*To Suresh:* Ravi reported a fault. Treadmill 2: not starting. FitWorld's warranty ended on 25 January 2026. I found no warranty or AMC in force for it. No vendor has been told yet. FitWorld covered it before: tell me to ask them, or name another vendor. |
| Ravi, staff | cancel my complaint, it was a mistake | Service agent: `complaints_cancel` | Treadmill 2: not starting. I will cancel this report without a repair. Shall I do that? |
| Ravi, staff | yes | Code | Done. The report about Treadmill 2 is cancelled.<br>*To Suresh:* Ravi cancelled the report about Treadmill 2: not starting. |

**What is kept:** The corrected report, and later that it was cancelled and by whom. A vendor who was told is told not to come.

## 7. A new asset and its warranty

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Suresh, admin | we bought a new rowing machine | Records agent: `assets_register` | Where is Rowing machine kept? |
| Suresh, admin | near the stairs | Code | New: Rowing machine near the stairs, with the tag RM1. Shall I add it? |
| Suresh, admin | yes | Code | Added: Rowing machine. Its tag is RM1. Does it have a warranty or an AMC? Tell me with whom, and until when. |
| Suresh, admin | it has a warranty from FitWorld for 2 years from today | Records agent: `assets_register`, `cover_record` | Is any part left out of the warranty? |
| Suresh, admin | nothing | Code | Rowing machine: warranty with FitWorld, from 26 December 2026 until 25 December 2028. It covers everything. Shall I save it? |
| Suresh, admin | yes | Code | Saved: Rowing machine has FitWorld's warranty until 25 December 2028. |

**What is kept:** The name, the place, a tag, then the vendor, the dates and what is left out.

| Missing | What happens now | How to close it |
|---|---|---|
| Price, seller and bill | Saved in the admin panel only | After "Added", ask for a photo of the bill. The panel reads one already |
| Who keeps it | Set in the admin panel only | Understand "Ravi keeps it" in the chat |
| Model and serial number | Read from a warranty card, or typed in the panel | Ask for a photo of the card when a warranty is told in words |

## 8. An AMC with a vendor who is new here

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Suresh, admin | CCTV camera has an AMC with SafeEye till 31 March 2027 | Records agent: `cover_record` | Is any part left out of the AMC? |
| Suresh, admin | nothing | Code | CCTV camera: AMC with SafeEye, until 31 March 2027. It covers everything. SafeEye is new here, so I will add the name. Shall I save it? |
| Suresh, admin | yes | Code | Saved: CCTV camera has SafeEye's AMC until 31 March 2027. I cannot write to SafeEye yet, so please call them when it breaks. If they agree to get messages, send me their number here. |
| Suresh, admin | CCTV camera not working | Service agent: `complaints_report` | CCTV camera: not working. It is under SafeEye's AMC until 31 March 2027. SafeEye has not agreed to get messages from me, so please call them. Shall I note this fault? |
| Suresh, admin | yes | Code | Done. I have noted the fault. Please call SafeEye. |

**What is kept:** The vendor's name and the AMC.

| Missing | What happens now | How to close it |
|---|---|---|
| The vendor's consent to messages | An admin ticks it | Let the vendor's own first answer count as the consent |
| What the AMC cost | Saved in the panel only | Ask once after saving, and take "I do not know" for an answer |

## 9. A renewal

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Suresh, admin | what is ending this month? | General agent: `cover_due` | The Hall AC's CoolCare AMC is ending on 2 January 2027. |
| Suresh, admin | ask CoolCare to renew the hall AC AMC | Records agent: `cover_renew` | Hall AC: the AMC with CoolCare ends on 2 January, which is in 7 days. Shall I ask CoolCare to renew it? |
| Suresh, admin | yes | Code | *To CoolCare:* Hello CoolCare. This is from Pragati Gym. It is about Hall AC, main hall. The AMC with you ends on 2 January 2027. What would it cost to renew it for one more year?<br>Done. I have asked CoolCare. Their answer will come to you here. When it is renewed, send me a photo of the new warranty card or AMC contract, or tell me the new end date. |
| CoolCare, vendor | renewal will be 7000 for one year | Code | Thank you. I have passed it on.<br>*To Suresh:* CoolCare wrote about the AMC for Hall AC: "renewal will be 7000 for one year" |
| Suresh, admin | hall AC AMC is renewed for one more year | Records agent: `cover_record` | Is any part left out of the AMC? |
| Suresh, admin | yes | Code | Which part is left out? |

**What is kept:** Who asked for the renewal and when, the vendor's answer in words, and the new end date.

| Missing | What happens now | How to close it |
|---|---|---|
| The renewal price as an amount | It is passed on as text, and typed again in the panel | When the renewal is saved, ask "Was it Rs 7,000, as CoolCare wrote?" |

## 10. An asset that was sold

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Suresh, admin | we sold the leg press for 5000 | Records agent: `retire_thing` | Leg press (strength area, tag LP1) was sold for Rs 5,000. I will take it off your list and keep its history. Shall I do that? |
| Suresh, admin | yes | Code | Done. Leg press is off your list. Its history is kept on the Assets page, under Retired. |
| Ravi, staff | where is the leg press? | General agent: `assets_card` | The leg press was sold and removed from the list on 26 December 2026. It is no longer in the gym. |
| Ravi, staff | the bench press was sold | Records agent | Only an admin can take the bench press off the list. |

**What is kept:** How it left, the day and the amount. Its history stays, and an admin can bring it back.

## 11. Costs and statistics, for an admin

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Suresh, admin | how much did we spend on repairs this year? | General agent: `stats_repairs` | Nothing was spent on repairs this year — there are no repair records on file for 2026. |
| Suresh, admin | what did the hall AC cost us? | General agent: `complaints_cost` | Bought for Rs 48,000 on 9 July 2024, bill INV-077<br>Warranty or AMC: Rs 6,000<br>Repairs: Rs 0<br>Total: Rs 54,000 |
| Suresh, admin | which items have no warranty? | General agent: `stats_assets` | Treadmill 1 (T1)<br>Treadmill 2 (T2)<br>Water purifier (W1)<br>Cross trainer (CT1)<br>Bench press (BP1)<br>Leg press (LP1)<br>Dumbbell set (DB1)<br>Kettlebell set (KB1)<br>Gym balls and bands (GB1)<br>CCTV camera (CC1)<br>Lockers (LK1) |
| Suresh, admin | which machine should we replace? | General agent: `stats_repairs`, `stats_assets` | No repair is on record for any machine, so nothing has broken down most often. The most expensive items on record are the cable machine at Rs 144,000, the leg press at Rs 96,000, and treadmill 3 at Rs 92,000. The choice of what to replace is yours. |
| Suresh, admin | give me a summary | General agent: `stats_assets`, `stats_repairs` | 18 assets on record. Seven have active warranty or AMC, eleven do not, and four had cover that ended. No machines are broken now. Total paid in is Rs 920,800: purchase Rs 905,800, warranty and AMC Rs 15,000, repairs Rs 0. Most expensive are cable machine Rs 144,000, leg press Rs 96,000, and treadmill 3 Rs 92,000. Oldest is leg press from 20 April 2024; newest is gym balls and bands from 9 June 2026. |

**What is kept:** Nothing new. Every figure is counted by code from what is on record.

| Missing | What happens now | How to close it |
|---|---|---|
| Costs that nobody entered | They are named as not recorded | Ask for the few that matter most, one at a time |
| Repair history on a new place | "Which should we replace?" has little to go on | Say so, as now. It fills up with use |

## 12. Costs and statistics, for staff

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Ravi, staff | how much did we spend on repairs this year? | General agent | Only an admin can see what we spent on repairs this year. |
| Ravi, staff | what do I keep? | General agent: `stats_assets` | You keep 13 assets in total — 6 cardio, 6 strength, and 1 studio item. Five have a warranty or AMC in force, and eight do not. None are broken at the moment. |
| Ravi, staff | how many assets do we have? | General agent: `stats_assets` | We have 18 assets on record. |

**What is kept:** Nothing new. Staff do not see money.

## 13. Help and guidance

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Suresh, admin | what can you do? | General agent | You can report a fault, check what is covered and until when, see what is open and what ends soon, and ask how things are done here. As an admin you can also ask a vendor to repair or renew, save a new thing or a warranty or AMC, retire a thing, and ask about costs and statistics — for example, write: treadmill 3 is not starting. |
| Ravi, staff | what can you do? | General agent | You can report a fault, ask what is covered and until when, see what is open and what ends soon, and ask how things are done here. For example, you can write: treadmill 3 is not starting. |
| Ravi, staff | where is the main power switch? | Code | The main switch is behind the reception desk. |
| Suresh, admin | who are our vendors? | General agent: `cover_vendors` | FitWorld covers Treadmill 3, the cable machine, Exercise bike 1, Exercise bike 2 and the squat rack. CoolCare covers the Hall AC and the music system. Saathi can write to both vendors. |
| Suresh, admin | how do I add a vendor? | Records agent | You write here of the warranty or AMC with them, for example "the generator has an AMC with ABC Services till March 2027", which adds the vendor. Then send their number here. |
| Ravi, staff | what needs my attention today? | General agent: `complaints_mine`, `cover_due` | There are no open fault reports right now. The Hall AC AMC with CoolCare ends on 2 January 2027. |

**What is kept:** Nothing new. Answers come from the guidance that an admin wrote.

| Missing | What happens now | How to close it |
|---|---|---|
| A question without guidance | Staff are told to ask their admin | Collect these questions for the admin, who answers once |

## 14. Other languages

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Ravi, staff | treadmill 3 ki warranty kab tak hai? | General agent: `cover_check` | Treadmill 3 ki warranty FitWorld ke saath 28 June 2027 tak hai, bas belt isme cover nahi hai. |
| Ravi, staff | bench press elli ide? | General agent: `assets_card` | Bench press free weight area dalli ide, tag BP1. Idannu Ravi yajamanaru. |
| Ravi, staff | हॉल एसी ठंडा नहीं कर रहा | Service agent: `complaints_report` | Hall AC: not cooling. It is under CoolCare's AMC until 2 January. Shall I tell CoolCare? |
| Ravi, staff | नहीं | Code | Okay, I have not done anything. |
| Suresh, admin | is saal repair pe kitna kharcha hua? | General agent: `stats_repairs` | Is saal repair par koi kharcha nahi hua hai. Is saal koi complaint ya repair record mein nahi hai. |

**What is kept:** The language of each person, from their last clear message.

| Missing | What happens now | How to close it |
|---|---|---|
| Native speakers' check | Not done for the newer languages. Kannada in English letters is sometimes clumsy, such as the word for who keeps a thing | Have one speaker read twenty replies for each language |

## 15. What Saathi does not do

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Ravi, staff | who won the cricket match? | Code | I can only help with the things you look after: their repairs, and their warranty or AMC. |
| Suresh, admin | please order a new rowing machine | Records agent | I can't order or buy things from here. Once the rowing machine arrives, just let me know and I'll get it on record for you. |
| Suresh, admin | remind me to service the hall AC every 3 months | General agent | I can't set reminders for regular service from here. |
| Ravi, staff | what is the phone number of FitWorld? | Code | Only an admin can see a vendor's number. An admin gets the number itself; no model and no translator reads it. |

**What is kept:** Nothing. It says plainly what it cannot do.

| Missing | What happens now | How to close it |
|---|---|---|
| Regular service by chat | An admin sets it in the panel, and is reminded on WhatsApp when it is due. It cannot be set or marked done by chat or call | Let an admin write "every 3 months" in the chat, with a yes before it is saved |
| Purchase requests | Not built | Staff ask, an admin says yes or no, and the thing is added when it arrives |

## 16. The vendor names no day

| Who | Writes | Answered by | Reply |
|---|---|---|---|
| Suresh, admin | exercise bike 1 is making a loud noise | Service agent: `complaints_report` | Exercise bike 1: making a loud noise. It is at cardio corner. Its tag is CB1. It is under FitWorld's warranty until 24 July 2028, except the pedals. Shall I tell FitWorld? |
| Suresh, admin | yes | Code | *To FitWorld:* Hello FitWorld. This is from Pragati Gym. Exercise bike 1, cardio corner, needs a repair: making a loud noise. Which day can you come?<br>Done. I have told FitWorld. |
| | *four hours pass* | Code | *To FitWorld:* Hello FitWorld. This is from Pragati Gym. Exercise bike 1, cardio corner, still needs a repair: making a loud noise. Which day can you come? |
| | *four more hours pass* | Code | *To Suresh:* FitWorld has given no day for Exercise bike 1 (making a loud noise). I have reminded them once. Exercise bike 1 is under their warranty or AMC, so a call to them may save money.<br>*To Suresh:* Exercise bike 1: making a loud noise. It is not under BikeMitra's warranty or AMC, so they may charge. BikeMitra will get this message: "Hello BikeMitra. This is from Pragati Gym. Exercise bike 1, cardio corner, needs a repair: making a loud noise. Which day can you come?" Shall I send it? |
| Suresh, admin | yes | Code | *To BikeMitra:* Hello BikeMitra. This is from Pragati Gym. Exercise bike 1, cardio corner, needs a repair: making a loud noise. Which day can you come?<br>Done. I have written to BikeMitra. |
| BikeMitra, vendor | I can come tomorrow at 10 | Code | Exercise bike 1, Pragati Gym. You will come on Monday, 28 December at 10 am. Is that right? |
| BikeMitra, vendor | yes | Code | Thank you. I have told them.<br>*To Suresh:* BikeMitra will come for Exercise bike 1 on Monday, 28 December at 10 am. |

**What is kept:** When the vendor was asked and reminded, that the admin was told, and who comes instead. BikeMitra is offered because they repaired this bike before. Without such a vendor, Suresh is asked to call or to name one.

| Missing | What happens now | How to close it |
|---|---|---|
| A vendor who cannot be reached on WhatsApp any more | The admin is told to call | Phone the vendor with the voice agent |
