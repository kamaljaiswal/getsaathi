<p align="center">
  <img src="src/saathi/app/page/mark.svg" width="84" alt="The Saathi mark: a tick inside a chat bubble" />
</p>

<h1 align="center">Asset Saathi</h1>

<p align="center"><b>Every day someone says "I'll call them tomorrow". Send one message, and the repair gets done.</b></p>

<p align="center">
  Say what is broken, in your own language. Saathi finds the machine, checks who must repair it,<br/>
  and tells the right vendor once you say yes.<br/>
  Built on Sarvam for the <b>Stop Procrastinating</b> track of the Sarvam Year-End Hackathon 2026.
</p>

<p align="center">
  <a href="https://getsaathi.azure.synergon.ai/simulation"><b>Open the live demo →</b></a> ·
  <a href="https://youtu.be/WiSCEqj4toI"><b>Watch it on WhatsApp (2:44)</b></a> ·
  Full web demo (3:34): <a href="https://youtu.be/lA6TkGrjWRs">English</a>, <a href="https://youtu.be/hmHaWWqGoaA">हिन्दी</a> ·
  <a href="#try-it-in-two-minutes">Try it</a> ·
  <a href="#how-sarvam-is-used">How Sarvam is used</a> ·
  <a href="#how-it-works">How it works</a>
</p>

<p align="center">
  <a href="https://github.com/kamaljaiswal/getsaathi/actions/workflows/check.yml"><img alt="Automated checks" src="https://github.com/kamaljaiswal/getsaathi/actions/workflows/check.yml/badge.svg?branch=main" /></a>
  <img alt="English and 13 Indian languages" src="https://img.shields.io/badge/chat-English_%2B_13_Indian_languages-0f6e63" />
  <img alt="Text, photo, voice note and web call" src="https://img.shields.io/badge/talk_by-text,_photo,_voice-c2410c" />
</p>

<p align="center">
  <a href="https://getsaathi.azure.synergon.ai/simulation"><img src="docs/images/simulation.png" width="860" alt="The simulation. Ravi, a staff member, reports that treadmill 3 is not starting. FitWorld, the vendor, answers in Hindi that they come tomorrow at 11. Suresh, the manager, is told both. A strip above shows the repair going from Reported to Closed." /></a>
</p>

<p align="center"><sub>One repair, three people. The gym, its people and its vendors are made up.</sub></p>

## The problem

A treadmill stops. Somebody means to call the vendor. Nobody knows if the warranty is still on, or where the card is. A week later it is still broken, or the place has paid for a repair that was free.

Most places keep repairs and warranties in memory, WhatsApp groups and paper. So the call is put off, and the record is never up to date.

## What Saathi does

**It turns "tomorrow" into one message.** Here Ravi, who works at a gym, writes in English and answers in Kannada:

> **Ravi:** treadmill is not starting<br/>
> **Saathi:** Which one: Treadmill 1 by the window, Treadmill 2 in the middle or Treadmill 3 near the door?<br/>
> **Ravi:** mooru *(three)*<br/>
> **Saathi:** Treadmill 3: not starting. It is near the door. It is under FitWorld's warranty until 30 June 2027, except the belt. Shall I tell FitWorld?<br/>
> **Ravi:** haudu *(yes)*<br/>
> **Saathi:** Done. I have told FitWorld.

Then it follows the repair to the end, so nobody has to remember it.

| | |
|---|---|
| **Repairs, start to finish** | The report, the vendor's day, "is it working now?", and closing with what it cost. A report made by mistake can be cancelled, and the vendor is told not to come. |
| **Who pays** | Warranty first, then AMC (a yearly service contract). With neither, a manager can still ask a vendor, and is told it may be charged. |
| **Reminders before cover ends** | 30, 7 and 1 days before, a manager is asked whether to write to the vendor. |
| **A photo instead of a form** | Send the warranty card or AMC paper. Saathi reads it, and a manager says yes before it is saved. |
| **One page for each asset** | Cover, details, serial number, cost, and one history from the day it was bought to the day it left. |
| **Questions about money** | "How much did we spend on repairs this year?" Code counts, never the model. Staff never see money. |
| **Asset checks** | Mark each thing as here, moved, not found or damaged, and download the result as a CSV. |
| **Retiring** | Sold, scrapped, given away or lost. It leaves the list, its history stays, and it can be brought back. |
| **Your own guidance** | Add answers and documents (PDF, text or Markdown). Saathi answers from them. |

## Screens

<table>
  <tr>
    <td width="50%"><img src="docs/images/panel-home.png" alt="The admin panel's Home page: 18 assets, 1 open repair, 1 cover ending in 30 days, what is coming up, and what was paid for repairs" /><br/><sub><b>Admin panel, Home</b><br/>What needs you, what is coming up, and what was paid</sub></td>
    <td width="50%"><img src="docs/images/panel-asset.png" alt="The page of Treadmill 3: call FitWorld first, the visit that is booked, what the warranty covers, and its history since it was bought" /><br/><sub><b>One asset</b><br/>Who to call first, what is covered, and its whole history</sub></td>
  </tr>
</table>

<p align="center">
  <a href="https://youtu.be/WiSCEqj4toI"><img src="docs/images/whatsapp-hindi.png" width="860" alt="A frame of our demo video. On WhatsApp, a voice note says treadmill 3 is not working. Saathi answers in Hindi that it is under FitWorld's warranty until 27 June 2027, except the belt, and asks whether to tell FitWorld, with Yes and No buttons." /></a><br/>
  <sub><b>The same thing on WhatsApp</b>, with a voice note, in Hindi. <a href="https://youtu.be/WiSCEqj4toI">Watch the whole repair, on two phones (2:44)</a></sub>
</p>

## Try it in two minutes

Open the **[live demo](https://getsaathi.azure.synergon.ai/simulation)** and pick **Pragati Gym**. You play everybody. Nothing can reach a real phone, and your copy is deleted after 24 hours.

1. As **Ravi** (staff), write `treadmill is not starting`. Saathi asks which one. Write `the third`, then `yes`.
2. As **FitWorld** (vendor), write `kal 11 baje aa jaunga` ("I will come tomorrow at 11"), then `yes`. Everyone hears the day.
3. As **FitWorld**, write `kaam ho gaya` ("the work is done"), then `yes`. Ravi is asked if it works. Answer `yes it is working`, and Suresh, the manager, is asked what it cost before it is closed.
4. As **Ravi**, write `burning smell from treadmill 2`. A warning comes before anything else.
5. Tick **Which agent and tool answered** to see who did what.
6. Press **Admin panel** to see the same repairs as their manager does.

Want the whole story? **The life of one asset, step by step**, at the top of the page, leads through nine steps from buying to retiring, and writes each message for you. More real talks, with every reply and the gaps we found, are in [docs/SCENARIOS.md](docs/SCENARIOS.md).

## How Sarvam is used

| Sarvam product | Model or API the code calls | Does | Code |
|---|---|---|---|
| [Token Factory](https://docs.sarvam.ai/api/token-factory) | `sarvam-105b` for the Service and Records agents, `deepseekv4.1-flash-1214` for the General agent, on `/v2/chat/completions` | understands the message and picks the tool. If one is busy or stuck, the other answers | [chat.py](src/agentkit/sarvam/chat.py) |
| Token Factory | `sarvam-prism`, with `clef` behind it, on the Decisions API (`/v2/systemone`) | chooses which agent should answer, sees when you are correcting it, and watches for danger | [router.py](src/agentkit/sarvam/router.py) |
| Token Factory | `embeddinggemma-2`, on `/v2/embeddings` | finds the passage of a document by what it means | [embed.py](src/agentkit/sarvam/embed.py) |
| Mayura and Sarvam-Translate | `mayura:v1`, and `sarvam-translate:v1` for Urdu, Assamese and Nepali | says our answers in thirteen Indian languages, in the letters the person writes in | [translate.py](src/agentkit/sarvam/translate.py) |
| Saaras | `saaras:v4` | turns a voice note, on WhatsApp or in the simulation, of up to 30 seconds into words | [speech.py](src/agentkit/sarvam/speech.py) |
| Document AI | extract jobs, and a workflow for bills | reads a warranty card or AMC paper from its photo, and a bill when a workflow is named in `.env` | [documents.py](src/agentkit/sarvam/documents.py), [flow.py](src/agentkit/sarvam/flow.py) |
| Voice agents | Sarvam's voice agent service | talk with staff, managers and vendors | [calls.py](src/saathi/app/calls.py), [voice/AGENT.md](voice/AGENT.md) |

## How it works

**AI understands. Code decides.**

```mermaid
flowchart LR
  P[Message] --> Q[(Queue)] --> G{Danger? An answer<br>to our question?}
  G -- no --> R{Prism: which agent?}
  R --> S[Service agent]
  R --> N[General agent]
  R --> K[Records agent]
  S & N & K --> M[MCP server<br>checks the role]
  M --> D[Draft]
  G -- yes --> D
  D -- "person says yes" --> C[Code checks again<br>and saves] --> O[(Messages out)]
```

- **In chat and the panel, nothing is saved without a yes.** The model can only prepare a draft. Code saves it, after a person agrees to the question they were sent.
- **Code decides who pays,** from the contracts: warranty first, then AMC. The model never decides.
- **Danger comes first.** Smoke, sparks or somebody hurt: a warning goes out before anything else.
- **It asks when it is unsure,** one question at a time, in words. A yes or no can be tapped; there are no other menus.
- **Every tool checks who is asking.** Agents are [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) nodes made from small YAML files. Their tools come from one [FastMCP](https://gofastmcp.com) server that checks the person's role each time.

| Agent | Looks after |
|---|---|
| [Service](src/saathi/app/agents/service.yaml) | faults, repairs, vendors' visits, cancelling a report |
| [General](src/saathi/app/agents/general.yaml) | questions: where a thing is, what covers it, what it cost, statistics, and the place's guidance |
| [Records](src/saathi/app/agents/records.yaml) | new things, warranties and AMCs, renewals, retiring a thing |

Each agent's file names its model and a backup, so another model of Token Factory can be tried by changing one line. One message can need two agents: each does its part and hands the rest over. Voice calls use a separate Sarvam voice agent.

<details>
<summary><b>How it looks things up</b></summary>
<br/>

**Warranties and AMCs are not searched.** Each is a record of a machine, a vendor, dates and parts. Code reads the records of the machine you mean and decides who pays.

**Guidance** is what an admin writes on the panel: answers to common questions, and documents (PDF, text or Markdown). Many answers can be added at once from a CSV file with `question` and `answer` columns; [`sample/gym-answers.csv`](sample/gym-answers.csv) is a made-up one.

- A question that matches a written answer gets that answer as it is, with no model writing it.
- Otherwise an agent asks for the three best passages of the documents, and answers from them.
- Passages are ranked by meaning, with `embeddinggemma-2`, so a question need not use the document's words. A code such as `E4` is also looked for as written.
- If the embedding service is off or fails, passages are found by keyword with Postgres full-text search.

The numbers are kept in a Postgres column and compared in the app; there is no vector database.

</details>

<details>
<summary><b>How voice calls stay safe</b></summary>
<br/>

Staff and managers can ask what is on record and report a fault by talking. A vendor can name a day, say they cannot come, or say the number is wrong. It runs on a Sarvam voice agent, set up as in [voice/AGENT.md](voice/AGENT.md).

- **Who is calling comes from our records,** from the phone number or the chat the call button was pressed in, never from what is said.
- **The agent has a few narrow tools,** each needing our key. After the first, each also needs a short-lived signed pass for that one caller.
- **A new fault takes two steps.** The server first returns the question to ask and saves nothing. It saves only on a second call that carries that question's signed slip and a yes.
- **A vendor's answer is saved in one step.** The voice agent is told to read the day back and wait for a yes before it calls the server; the server does not check for that yes. Every voice save is logged.

</details>

## Languages

Saathi chats in English and **thirteen Indian languages**, and answers in the language of the person's last clear message: Hindi, Kannada, Tamil, Telugu, Bengali, Marathi, Gujarati, Malayalam, Punjabi, Odia, Urdu, Assamese and Nepali. Hindi and Kannada can also be written in English letters.

<details>
<summary><b>What is tested in each language</b></summary>
<br/>

| Language | | Written in its own letters | Written in English letters | Voice note to text |
|---|---|---|---|---|
| Hindi | हिन्दी | Yes | Yes | Tested |
| Kannada | ಕನ್ನಡ | Yes | Yes | Tested |
| Tamil | தமிழ் | Yes | Not yet | Tested |
| Telugu | తెలుగు | Yes | Not yet | Tested |
| Bengali | বাংলা | Yes | Not yet | Tested |
| Marathi | मराठी | Yes | Not yet | Tested |
| Gujarati | ગુજરાતી | Yes | Not yet | Tested |
| Malayalam | മലയാളം | Yes | Not yet | Tested |
| Punjabi | ਪੰਜਾਬੀ | Yes | Not yet | Tested |
| Odia | ଓଡ଼ିଆ | Yes | Not yet | Tested |
| Urdu | اردو | Yes | Not yet | Not tried yet |
| Assamese | অসমীয়া | Yes | Not yet | Not tried yet |
| Nepali | नेपाली | Yes | Not yet | Not tried yet |

"Tested" means with computer-made speech. On WhatsApp itself, voice notes have been tried in English and Hindi. Native speakers have not yet checked the yes, no and danger words of the languages other than Hindi and Kannada.

</details>

## Limits, and what is not built yet

- WhatsApp is open only to numbers on an approved list. Voice notes there have been tried in English and Hindi, not yet in every language.
- There is no telephone number for calls in or out.
- People and vendors can be changed in the panel, not yet added or removed there. There are no report pages.
- Asset checks are done in the panel, not yet by chat. There are no QR labels.
- Reminders for regular service, purchase requests and book value are not built.
- The fine print of a warranty paper is not searched: its dates, parts and exclusions are kept.

**Where data goes:** what people write, their voice notes, and photos of papers are sent to Sarvam to be understood. Records are kept in your own Postgres database. The sound of a voice note is not kept there, only its words.

## Run it yourself

You need Docker and a [Sarvam API key](https://dashboard.sarvam.ai).

```bash
git clone https://github.com/kamaljaiswal/getsaathi.git && cd getsaathi
cp .env.example .env          # put your key in .env
docker compose up --build     # then open http://localhost:8000/simulation
```

Prefer a terminal? `docker compose run --rm --build app python -m saathi.app.chat`, then `ravi> treadmill is not starting`.

Everything else is optional: the admin panel, WhatsApp, voice calls, reading bills, and your own kind of place, which needs one file and no code. See **[docs/SETUP.md](docs/SETUP.md)**.

## Project structure

```text
src/agentkit/         the reusable part: agents, MCP server, queue, sign-in, WhatsApp, Sarvam
src/saathi/app/       the app: chat steps, web pages, panel API, voice tools
src/saathi/app/agents/    one YAML file for each agent, and the rules they share
src/saathi/modules/   one folder for each subject:
    people  vendors  assets  cover  complaints  checks  guidance  retire  stats
web/                  the admin panel, in Next.js
voice/                how the Sarvam voice agent is set up
sample/               made-up places to try
evals/                messages that test the real models
tests/                automated tests, no key needed
docs/                 set-up, how the parts fit together, and progress
```

The rules between these parts are in [docs/CONTRACT.md](docs/CONTRACT.md). Fifteen real talks, who answered each message, and what is still missing are in [docs/SCENARIOS.md](docs/SCENARIOS.md).

## Development

### Adding an agent or a module

- **An agent** is one file in `src/saathi/app/agents`: its name, what it is for, its tools, its skills and its prompt. The router and the other agents learn of it from that file. One agent says `takes: [unsure]` and one `takes: [danger]`.
- **A module** is one folder in `src/saathi/modules` with a `MODULE`: its tables, tools, skills and the changes it can make. Nothing else lists it.

The app does not start if a file names a tool that is not there, or a tool does not say who may use it.

### Tests

```bash
docker run -d --name getsaathi-test-db -e POSTGRES_PASSWORD=test -p 127.0.0.1:55440:5432 postgres:16-alpine
pip install -r requirements.txt pytest && PYTHONPATH=src python -m pytest -q     # no key needed
python evals/run.py                                                               # real models; needs the key
```

## The research behind it

The research was done with Sarvam CoWork:

- Article: [Beyond Asset Tracking: How Multi-Agent AI Can Transform Asset Lifecycle Management](https://www.linkedin.com/pulse/beyond-asset-tracking-how-multi-agent-ai-can-kamal-jaiswal-eddwc/)
- Post: [the research behind it](https://lnkd.in/p/gDeyzf2B)

<details>
<summary><b>The asset lifecycle in eight stages, and what Saathi does today</b></summary>
<br/>

**Live** works today; **Planned** is not built.

![The asset lifecycle in eight stages: plan and acquire, register, assign, track, maintain, cover, cost and retire. Each stage shows what is live in Asset Saathi and what is planned, with the daily repair loop, the asset check loop, survey figures and where to start.](docs/asset-lifecycle.png)

The survey figures come from [SFG20](https://modbs.co.uk/news/fullstory.php/aid/21017/Less_than_two_in_five_FM_professionals_have_100_25_accurate_asset_registers,_reveals_new_survey.html), [Limble](https://www.manufacturingdive.com/news/maintenance-teams-downtime-AI-limble/832416), [MySmartPrice](https://www.deccanchronicle.com/141225/business-latest/article/54-cent-online-shoppers-denied-warranty-least-once-survey) and Capterra (press release on Business Wire, 31 January 2023). Each asked a different group of people.

</details>

## Progress

See [what was built each day](docs/PROGRESS.md). This code was written from 25 December 2026. An earlier private prototype gave the design and the lessons.

## Licence

Copyright (c) 2026. All rights reserved: see [LICENSE](LICENSE).
