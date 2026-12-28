# Progress

## Day 1: 25 December 2026

[Watch the 60-second trailer](https://github.com/kamaljaiswal/getsaathi/releases/download/day-1/Saathi-trailer.mp4). It shows made-up sample data. It was recorded during the day, before WhatsApp text and voice notes were added, so it lists WhatsApp as next.

### Built
- **Repairs, start to finish:** report a fault, ask the vendor, get a visit day, check that it works, close it with its cost.
- **Cover:** warranty or AMC is checked by code, and a manager is asked about a renewal before one ends.
- **Papers:** a warranty card or AMC paper is read from its photo, and a bill from a PDF or photo. Nothing is saved until a person agrees.
- **Danger first:** smoke, sparks or an injury gets a warning before anything else.
- **Languages:** English and thirteen Indian languages in chat.
- **Voice:** web calls with a Sarvam voice agent.
- **WhatsApp:** text chat, for approved numbers only.
- **Admin panel:** sign-in by WhatsApp code; assets, repairs, total cost and guidance.
- **Agents:** LangGraph agents with MCP tools that check who is asking.
- **Documents:** a passage is found by what it means, not only by its words.
- **Sarvam:** 105B, Clef and EmbeddingGemma 2 on Token Factory, Mayura, Sarvam-Translate, Saaras, Document AI and voice agents ([what each does](../README.md)).

### Checked
- 820 automated tests passed on the last full run.
- A repair was followed from report to closing on the running app.

### Not yet
- WhatsApp voice notes are built but not yet tried on WhatsApp.
- Calls on a telephone number.
- Native speakers checking the newer languages.

## Day 2: 26 December 2026

### Built
- **Asset checks:** a check of everything, one category or one place, with a CSV of the result.
- **Categories and keepers** for each thing.
- **Retiring:** sold, scrapped, given away or lost, from the chat or the panel. The history stays, and it can be brought back.
- **Statistics** in the chat and on Home: counted by code, for any month, year or vendor.
- **The life of one asset** on its page, and as a guided story in the simulation.
- **Cancelling a report** that was a mistake. The vendor is told not to come.

### Fixed, after playing nine scenarios from start to finish
- "One more year" and "from today" are understood for a warranty or an AMC.
- An AMC for something on record no longer tries to add a second one.
- A vendor's "I cannot come this week" is no longer taken as a refusal.
- A repair the place did by itself can be closed with its cost.
- "Tomorrow at 11" keeps the hour.
- Costs are added up over every asset, not only the first twenty.
- Hindi and Kannada in English letters get an answer in the same letters.
- Statistics are answered where nothing has been repaired yet. A safety rule used to hold some of these answers back; what it holds back is now logged.
- Messages are laid out for a phone: the asset in bold, the question apart, lists with points and headings.
- After a fault is noted, the admin is told who can be asked to repair it, and can remind that vendor.
- WhatsApp shows "typing" while an answer is written. Tested without WhatsApp so far.
- Each kind of place says how Saathi speaks there: what a thing is called, the tone, and examples of what people write. A gym has machines, an office has devices; the code and the agents are the same.
- Modules bring their own know-how: six skills beside their tools, so the agents' own prompts are shorter.
- "Which one is oldest?" is answered from the purchase days.
- Names and places stay as written in Hindi and other languages.

- When nothing can be done, Saathi says why. "Ask FitWorld to fix it" said "I did not understand" when that vendor gets no messages.
- An AMC and a warranty are counted apart: "how many are not in AMC?" is not the same as "how many have no cover?".
- "No, T2" always changes the report to the other machine, and what is wrong is not asked again.
- A repair done by the people themselves, or after a vendor refused, is no longer counted as that vendor's charge.
- A vendor's price is an amount: the vendor confirms it, an admin agrees or not, and it is offered again when the repair is closed. Staff do not see it.
- An admin can send a vendor's number in the chat, or share the contact. Saathi asks whether the vendor agreed to get messages. Only approved numbers are taken, and no model reads the number.
- An admin who says "it works" and then tells the cost closes the repair. That answer used to fail.
- Each agent has its own model on Sarvam's Token Factory, and a backup that answers when the first is busy or stuck.
- Messages from real phones go before those of simulation visitors, and one worker is kept for them.

### Checked
- 1,050 automated tests passed. The real models chose rightly in 108 of 109 messages.
- Seven model settings of Token Factory were compared on the same questions before each agent got its model.
- Twenty gym talks, 122 messages, were played on the WhatsApp road on our own machine: half were answered within 1.5 seconds, the slowest in 10.6.
- Before that, eighteen gym talks were played on three roads: WhatsApp with vendors connected, WhatsApp with none, and the simulation. WhatsApp was played on our own machine. Where both had vendors, all 98 messages went to the same agent and tools.
- Fifteen talks were played before that. [Every question and reply, and the gaps](SCENARIOS.md)

### Known
- A price for a renewal is still passed on in the vendor's own words, not as an amount.

## Day 3: 27 December 2026

### Built
- A weekly report as a PDF: what broke, what was fixed, what it cost, voice calls, cover that ends soon and what needs the owner. An admin asks for it on the new Reports page, or it starts by itself on Mondays when they turn that on.
- It is written by an agent on Sarvam Managed Agents, inside our own checks: our code counts, the agent writes the words into a fixed template, and a report with a number we did not count is not shown but made again.
- A brand kit for each place: name, logo, colour and a line at the bottom.
- A sixth situation in the simulation shows the managed agent at work, step by step.
- A vendor who names no day is reminded once by itself, after four hours, or one hour if it is urgent. If still no day comes, the admin is told and offered a vendor who repaired that thing before.
- The advice in a danger fits the danger: a person shut in a lift, or a patient on a machine, is not told to switch it off.
- The simulation starts at once with one story, fills the screen on a phone, shows each step as one plain line, and says when hours pass. The page introduces Asset Saathi below it.
- Every number and date in an agent's reply is checked against what the tools, the records and the talk gave. An agent whose words may not go out is told why and gets one more try.

### Checked
- Eight reports were made by the real agent on made-up places. All passed on their first try; seven took 22 to 32 seconds, and one nearly six minutes because the agent fell silent. Since then a new try begins after two minutes.
- 1,418 automated tests passed.
- Thirteen whole talks with the real models, run three times, all went well. Twice the new check caught an agent that made up how many days were left on a contract, and the second try put it right.
- The real models chose rightly in 122 of 123 messages.

### Not yet
- A monthly report, Excel, slides, other languages, and sending a report by email or WhatsApp.

## Day 4: 28 December 2026

### Built
- An asset is known by its ID. The company and model help too ("the RunWell R9"). Where it is kept is never asked, and is saved only if somebody mentions it.
- "Which one?" shows what tells them apart. Somebody who does not know is not asked again: the admin is told.
- A fault on something that is not on record is not lost. The admin hears of it, and one yes adds the asset and the fault.
- The vendor reads the ID, the model and whom to ask for.
- "What is overdue?" and "what should I do today?" now include regular services.
- A photo of a warranty card for something new is saved with one yes.

### Checked
- 1,432 automated tests passed.
- Eighteen whole talks with the real models all went well.
- The real models chose rightly in 128 of 130 messages.
