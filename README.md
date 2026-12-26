# Asset Saathi

**Every day someone says "I'll call them tomorrow". Send one message, and the repair gets done.**

A multi-agent AI platform that automates everyday business operations, starting with repairs, warranties and AMCs.

Saathi is an agent for anyone who looks after a place full of things that break. You say what is wrong, in your own language. It finds the right machine, checks whether a warranty or AMC (a yearly service contract) covers it, and tells the right vendor once you say yes. You can write, send a photo of a paper, send a voice note on WhatsApp, or talk.

Built for the Sarvam Year-End Hackathon 2026, track **Stop Procrastinating**.

```text
ravi>     treadmill is not starting
Saathi:   Which one: Treadmill 1 by the window, Treadmill 2 in the middle or Treadmill 3 near the door?
ravi>     mooru
Saathi:   Treadmill 3: not starting. It is near the door. It is under FitWorld's warranty until 30 June 2027, except the belt.
          Shall I tell FitWorld?
ravi>     haudu
Saathi:   Done. I have told FitWorld.
```

[Watch the 60-second trailer](https://github.com/kamaljaiswal/getsaathi/releases/download/day-1/Saathi-trailer.mp4) (day 1, made-up data)

## Contents

- [Quick start](#quick-start)
- [What it does](#what-it-does)
- [Indian languages supported](#indian-languages-supported)
- [Why this problem](#why-this-problem)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Setting up the rest](#setting-up-the-rest): admin panel, WhatsApp, voice, bills, your own place
- [Development](#development)
- [Progress](#progress)
- [Licence](#licence)

## Quick start

You need Docker and a [Sarvam API key](https://dashboard.sarvam.ai).

1. `git clone https://github.com/kamaljaiswal/getsaathi.git && cd getsaathi`
2. `cp .env.example .env`, then put your key in `.env`
3. `docker compose up --build`, then open http://localhost:8000/simulation
4. Pick a use case. You play everybody in it: the staff, the manager and the vendor.
5. Press **Admin panel** to see the same repairs as their manager does. **Send reminders** sends what is due to the manager. **Reset** starts the place again, and **Switch use case** picks another.

Prefer a terminal? `docker compose run --rm --build app python -m saathi.app.chat`, then `ravi> treadmill is not starting`.

The places, their people and their vendors are made up. Nothing can reach a real phone.

### A story to try

**The life of one asset, step by step** at the top of the simulation leads through nine steps, from buying to retiring. Press a step, and it writes the message for you.

The strip above the chats shows each repair from **Reported** to **Closed**, and whose turn is next.

| Who | Writes | What happens |
|---|---|---|
| Ravi (staff) | `treadmill 3 is not starting`, then `yes` | cover is checked and FitWorld is told |
| FitWorld (vendor) | `kal 11 baje aa jaunga`, then `yes` | the day is read back, and everyone hears it |
| Ravi | `burning smell from treadmill 2` | a warning comes first, and the manager hears at once |
| Ravi, then Suresh (manager) | `treadmill 1 is making a loud noise`, `yes`, then `ping FitWorld` | the warranty has ended: the manager reads the whole message, is told it may be charged, and agrees before it goes |
| FitWorld | `kaam ho gaya` | the people of the place are asked if it works, then it is closed with what it cost |

## What it does

- **Repairs, start to finish:** the report, the vendor's day, "is it working now?", and closing with what it cost, on a web page and in the terminal. A report made by mistake can be cancelled, and the vendor is told not to come.
- **Cover:** warranty, then AMC. A manager can also ask a vendor about something with neither, and is told it may be charged.
- **Renewals:** 30, 7 and 1 days before a warranty or AMC ends, a manager is asked whether to ask the vendor.
- **Adding things:** by telling it in a chat or the panel, or by a photo of the warranty card or AMC paper, with a manager's yes.
- **Asset checks:** an admin starts a check of everything, one category or one place. Anyone signed in marks each thing as here, moved, not found or damaged. Damaged opens the usual repair question; a new place is saved only when an admin says so. The result can be downloaded as a CSV.
- **Retiring things:** an admin says in the chat or the panel that something was sold, scrapped, given away or lost. It leaves the list, its history and tag stay, and it can be brought back.
- **Statistics:** an admin asks "how much did we spend on repairs this year?", "which vendor has the most open repairs?" or "what does Ravi keep?". Code counts, never the model, and Home in the panel shows the same figures. Staff never see money.
- **One page for each asset:** cover, details, serial number, cost, and one history from the day it was bought to the day it left.
- **Guidance:** written answers (one at a time or from a CSV file) and documents (PDF, text or Markdown) added on the panel's Guidance page.
- **Voice:** reporting a fault and naming a visit day by talking.
- **WhatsApp:** text works with a real number.
- **Admin panel:** sign-in, with Home, Assets, Checks, Repairs, People and Guidance pages. An admin can correct a thing's name, place, category and keeper. On Guidance an admin can drop in a document and try a question to see what would be found.

### What does not work yet

- WhatsApp voice notes are built but not yet tried on WhatsApp.
- There is no telephone number for calls in or out.
- People and vendors can be changed in the panel, not yet added or removed there. There are no report pages.
- Asset checks are done in the panel, not yet by chat. There are no QR labels.
- Reminders for regular service, purchase requests and book value are not built.
- The fine print of a warranty paper is not searched: its dates, parts and exclusions are kept.

## Indian languages supported

Saathi chats in English and **thirteen Indian (Indic) languages**, and answers in the language of the person's last clear message.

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

"Tested" means with computer-made speech. Voice notes have not yet been tried on WhatsApp itself. Native speakers have not yet checked the yes, no and danger words of the languages other than Hindi and Kannada.

## Why this problem

Most places run repairs and warranties from memory, WhatsApp groups and paper, so the record is never up to date. The research was done with Sarvam CoWork:

- Article: [Beyond Asset Tracking: How Multi-Agent AI Can Transform Asset Lifecycle Management](https://www.linkedin.com/pulse/beyond-asset-tracking-how-multi-agent-ai-can-kamal-jaiswal-eddwc/)
- Post: [the research behind it](https://lnkd.in/p/gDeyzf2B)

### The asset lifecycle, and what Saathi does today

Eight stages, from planning to retiring. **Live** works today; **Planned** is not built.

![The asset lifecycle in eight stages: plan and acquire, register, assign, track, maintain, cover, cost and retire. Each stage shows what is live in Asset Saathi and what is planned, with the daily repair loop, the asset check loop, survey figures and where to start.](docs/asset-lifecycle.png)

The survey figures come from [SFG20](https://modbs.co.uk/news/fullstory.php/aid/21017/Less_than_two_in_five_FM_professionals_have_100_25_accurate_asset_registers,_reveals_new_survey.html), [Limble](https://www.manufacturingdive.com/news/maintenance-teams-downtime-AI-limble/832416), [MySmartPrice](https://www.deccanchronicle.com/141225/business-latest/article/54-cent-online-shoppers-denied-warranty-least-once-survey) and Capterra (press release on Business Wire, 31 January 2023). Each asked a different group of people.

## How it works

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
- **Danger comes first.** Smoke, sparks or somebody hurt: a warning goes out before anything else.
- **It asks when it is unsure,** one question at a time, in words. There are no menus.
- **Code decides who pays,** from the contracts: warranty first, then AMC. The model never decides.
- **Agents** are [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) nodes made from small YAML files. Their tools come from one [FastMCP](https://gofastmcp.com) server that checks who is asking each time.

### The agents

| Agent | Looks after |
|---|---|
| [Service](src/saathi/app/agents/service.yaml) | faults, repairs, vendors' visits, cancelling a report |
| [General](src/saathi/app/agents/general.yaml) | questions: where a thing is, what covers it, what it cost, statistics, and the place's guidance |
| [Records](src/saathi/app/agents/records.yaml) | new things, warranties and AMCs, renewals, retiring a thing |

Each agent's file names its model and a backup, so another model of Token Factory can be tried by changing one line. One message can need two agents: each does its part and hands the rest over. Voice calls use a separate Sarvam voice agent.

### Sarvam products used

| Sarvam product | Model or API the code calls | Does | Code |
|---|---|---|---|
| [Token Factory](https://docs.sarvam.ai/api/token-factory) | `sarvam-105b` for the Service and Records agents, `deepseekv4.1-flash-1214` for the General agent, on `/v2/chat/completions` | understands the message and picks the tool. If one is busy or stuck, the other answers | [chat.py](src/agentkit/sarvam/chat.py) |
| Token Factory | `sarvam-prism`, with `clef` behind it, on the Decisions API (`/v2/systemone`) | chooses which agent should answer, sees when you are correcting it, and watches for danger | [router.py](src/agentkit/sarvam/router.py) |
| Token Factory | `embeddinggemma-2`, on `/v2/embeddings` | finds the passage of a document by what it means | [embed.py](src/agentkit/sarvam/embed.py) |
| Mayura and Sarvam-Translate | `mayura:v1`, and `sarvam-translate:v1` for Urdu, Assamese and Nepali | says our answers in thirteen Indian languages, in the letters the person writes in | [translate.py](src/agentkit/sarvam/translate.py) |
| Saaras | `saaras:v4` | turns a WhatsApp voice note of up to 30 seconds into words | [speech.py](src/agentkit/sarvam/speech.py) |
| Document AI | extract jobs, and a workflow for bills | reads a warranty card or AMC paper from its photo, and a bill when a workflow is named in `.env` | [documents.py](src/agentkit/sarvam/documents.py), [flow.py](src/agentkit/sarvam/flow.py) |
| Voice agents | Sarvam's voice agent service | talk with staff, managers and vendors | [calls.py](src/saathi/app/calls.py), [voice/AGENT.md](voice/AGENT.md) |

### How it looks things up

**Warranties and AMCs are not searched.** Each is a record of a machine, a vendor, dates and parts. Code reads the records of the machine you mean and decides who pays.

**Guidance** is what an admin writes on the panel: answers to common questions, and documents (PDF, text or Markdown). Many answers can be added at once from a CSV file with `question` and `answer` columns; [`sample/gym-answers.csv`](sample/gym-answers.csv) is a made-up one.

- A question that matches a written answer gets that answer as it is, with no model writing it.
- Otherwise an agent asks for the three best passages of the documents, and answers from them.
- Passages are ranked by meaning, with `embeddinggemma-2`, so a question need not use the document's words. A code such as `E4` is also looked for as written.
- If the embedding service is off or fails, passages are found by keyword with Postgres full-text search.

The numbers are kept in a Postgres column and compared in the app; there is no vector database.

### How voice stays safe

Staff and managers can ask what is on record and report a fault by talking. A vendor can name a day, say they cannot come, or say the number is wrong. It runs on a Sarvam voice agent, set up as in [voice/AGENT.md](voice/AGENT.md).

- **Who is calling comes from our records,** from the phone number or the chat the call button was pressed in, never from what is said.
- **The agent has a few narrow tools,** each needing our key. After the first, each also needs a short-lived signed pass for that one caller.
- **A new fault takes two steps.** The server first returns the question to ask and saves nothing. It saves only on a second call that carries that question's signed slip and a yes.
- **A vendor's answer is saved in one step.** The voice agent is told to read the day back and wait for a yes before it calls the server; the server does not check for that yes. Every voice save is logged.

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
docs/                 how the parts fit together, and progress
```

The rules between these parts are in [docs/CONTRACT.md](docs/CONTRACT.md). Fifteen real talks, who answered each message, and what is still missing are in [docs/SCENARIOS.md](docs/SCENARIOS.md).

## Setting up the rest

Only the Sarvam key is needed to try Saathi. Everything below is optional, and its settings go in `.env`, which is never committed.

### Admin panel

At `/admin`. People sign in with their WhatsApp number and a 6-digit code: no passwords. Only numbers in `WHATSAPP_ALLOWED` that belong to somebody in the place get one, and the page never says which numbers it knows. Staff see their own reports; managers see what is stuck, read a reminder before it goes to the vendor, and close repairs. On the People page an admin can change names, languages, roles, vendors' consent and WhatsApp numbers: only numbers on the approved list, and only an owner changes an admin. Its questions are the same drafts as in the chat, so a yes in one place settles it in both.

It is written in Next.js in `web/`, and served as plain files by the Python app. For the code, name your approved Meta "authentication" template in `WHATSAPP_OTP_TEMPLATE`. Without one, a code only reaches people who wrote in the last 24 hours.

### WhatsApp

It stays off until the four WhatsApp values in `.env.example` are set. Point the webhook of your Meta app at `/whatsapp/webhook`, list the numbers that may use it in `WHATSAPP_ALLOWED` (empty means nobody), then connect people who agreed to it, with their numbers typed by you and stored only in your database:

`python -m saathi.app.connect sample/gym.yaml suresh=<number> fitworld=<number>`

### Voice calls

The **Call** button in the simulation appears once the voice lines in `.env` are filled. The agent reaches its tools over the internet, so they need a public `https` address. A real phone line is not connected. The set-up is in [voice/AGENT.md](voice/AGENT.md).

### Reading bills

On a thing's page, a manager can add its bill as a PDF or a photo. With `SARVAM_FLOW_ID` naming a Sarvam Document AI workflow that gives `purchase_invoice_*` fields, the date, seller, bill number, price, model and serial number are filled in to check; nothing is saved until the manager presses Save. Sarvam keeps the files its workflows read.

### Your own kind of place

**Another kind of place** is one more file in `sample/`, and no code. Compare `sample/gym.yaml` with `sample/office.yaml`, then run the chat with `office` at the end. Under `manner` it says how Saathi speaks there: `thing` (what one of its things is called), `tone`, and `examples` of what people write. These change words only, never a rule or who may do what.

Each made-up place is one file in `sample/`. Its things can be written there, or in a CSV beside it named as `assets: file.csv`; [sample/gym-assets.csv](sample/gym-assets.csv) is one, and another kind of thing needs only another file with the same columns. One row is one thing with its warranty or AMC, if it has one. The `..._days` columns count from the day the place is loaded (-400 is 400 days ago), so the story stays true on any day. Lists are split with `;`. `cover_vendor` is a `key` under `vendors`, and `keeper` a `key` under `people`. `category` is any word the place uses.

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

## Progress

See [what was built each day](docs/PROGRESS.md). This code was written from 25 December 2026. An earlier private prototype gave the design and the lessons.

## Licence

Copyright (c) 2026. All rights reserved: see [LICENSE](LICENSE).
