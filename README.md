# Asset Saathi

**Every day someone says "I'll call them tomorrow". Send one message, and the repair gets done.**

A multi-agent AI platform that automates everyday business operations, starting with repairs, warranties and AMCs.

Saathi is an agent for anyone who looks after a place full of things that break. You say what is wrong, in your own language. It finds the right machine, checks whether a warranty or AMC (a yearly service contract) covers it, and tells the right vendor once you say yes. You can write, send a photo of a paper, send a voice note on WhatsApp, or talk.

Built for the Sarvam Year-End Hackathon 2026, track **Stop Procrastinating**.

```text
ravi>     treadmill is not starting
Saathi:   Which one: Treadmill 1 by the window, Treadmill 2 in the middle or Treadmill 3 near the door?
ravi>     mooru
Saathi:   Treadmill 3: not starting. It is under FitWorld's warranty until 30 June, except the belt.
          Shall I tell FitWorld?
ravi>     haudu
Saathi:   Done. I have told FitWorld.
```

## Languages

English and thirteen Indian languages. Saathi answers in the language of the person's last clear message.

| Written in their own letters or English letters | Written in their own letters |
|---|---|
| Hindi, Kannada | Tamil, Telugu, Bengali, Marathi, Gujarati, Malayalam, Punjabi, Odia, Urdu, Assamese, Nepali |

A WhatsApp voice note is turned into words first. Speech-to-text was tested with computer-made speech in the first ten Indian languages; Urdu, Assamese and Nepali speech has not been tried. Native speakers have not yet checked the newer languages' yes, no and danger words.

## Why this problem

Market research done with Sarvam CoWork: [read the article](https://lnkd.in/p/gDeyzf2B).

## Try it

You need Docker and a [Sarvam API key](https://dashboard.sarvam.ai).

1. `git clone https://github.com/kamaljaiswal/getsaathi.git && cd getsaathi`
2. `cp .env.example .env`, then put your key in `.env`
3. `docker compose up --build`, then open http://localhost:8000/simulation
4. Pick a use case. You play everybody in it: the staff, the manager and the vendor.
5. Press **Admin panel** to see the same repairs as their manager does. **Send reminders** sends what is due to the manager. **Reset** starts the place again, and **Switch use case** picks another.

Prefer a terminal? `docker compose run --rm --build app python -m saathi.app.chat`, then `ravi> treadmill is not starting`.

The places, their people and their vendors are made up. Nothing can reach a real phone.

**Another kind of place** is one more file in `sample/`, and no code. Compare `sample/gym.yaml` with `sample/office.yaml`, then run the chat with `office` at the end.

## A story to try

The strip above the chats shows each repair from **Reported** to **Closed**, and whose turn is next.

| Who | Writes | What happens |
|---|---|---|
| Ravi (staff) | `treadmill 3 is not starting`, then `yes` | cover is checked and FitWorld is told |
| FitWorld (vendor) | `kal 11 baje aa jaunga`, then `yes` | the day is read back, and everyone hears it |
| Ravi | `burning smell from treadmill 2` | a warning comes first, and the manager hears at once |
| Ravi, then Suresh (manager) | `treadmill 1 is making a loud noise`, `yes`, then `ping FitWorld` | the warranty has ended: the manager reads the whole message, is told it may be charged, and agrees before it goes |
| FitWorld | `kaam ho gaya` | the people of the place are asked if it works, then it is closed with what it cost |

## Voice

Staff and managers can ask what is on record and report a fault by talking. A vendor can name a day, say they cannot come, or say the number is wrong. It runs on a Sarvam voice agent, set up as in [voice/AGENT.md](voice/AGENT.md).

- **Who is calling comes from our records,** from the phone number or the chat the call button was pressed in, never from what is said.
- **The agent has a few narrow tools,** each needing our key. After the first, each also needs a short-lived signed pass for that one caller.
- **A new fault takes two steps.** The server first returns the question to ask and saves nothing. It saves only on a second call that carries that question's signed slip and a yes.
- **A vendor's answer is saved in one step.** The voice agent is told to read the day back and wait for a yes before it calls the server; the server does not check for that yes. Every voice save is logged.

The **Call** button in the simulation appears once the voice lines in `.env` are filled. The agent reaches its tools over the internet, so they need a public `https` address. A real phone line is not connected.

## How it works

```mermaid
flowchart LR
  P[Message] --> Q[(Queue)] --> G{Danger? An answer<br>to our question?}
  G -- no --> R{Clef: which agent?}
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

| Sarvam product | Model or API the code calls | Does | Code |
|---|---|---|---|
| Sarvam 105B | `sarvam-105b` | understands the message and picks the tool | [chat.py](src/agentkit/sarvam/chat.py) |
| [Token Factory](https://docs.sarvam.ai/api/token-factory) | `clef`, on the Decisions API (`/v2/systemone`) | chooses which agent should answer, sees when you are correcting it, and watches for danger | [router.py](src/agentkit/sarvam/router.py) |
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

The code is in modules, one folder for each subject: `people`, `vendors`, `assets`, `cover`, `complaints`, `checks`, `guidance`. The reusable part is `src/agentkit`. See [docs/CONTRACT.md](docs/CONTRACT.md).

## Sample data

Each made-up place is one file in `sample/`. Its things can be written there, or in a CSV beside it named as `assets: file.csv`; [sample/gym-assets.csv](sample/gym-assets.csv) is one, and another kind of thing needs only another file with the same columns. One row is one thing with its warranty or AMC, if it has one. The `..._days` columns count from the day the place is loaded (-400 is 400 days ago), so the story stays true on any day. Lists are split with `;`. `cover_vendor` is a `key` under `vendors`, and `keeper` a `key` under `people`. `category` is any word the place uses.

## Adding an agent or a module
- **An agent** is one file in `src/saathi/app/agents`: its name, what it is for, its tools, its skills and its prompt. The router and the other agents learn of it from that file. One agent says `takes: [unsure]` and one `takes: [danger]`.
- **A module** is one folder in `src/saathi/modules` with a `MODULE`: its tables, tools, skills and the changes it can make. Nothing else lists it.

The app does not start if a file names a tool that is not there, or a tool does not say who may use it.

## Tests

```bash
docker run -d --name getsaathi-test-db -e POSTGRES_PASSWORD=test -p 127.0.0.1:55440:5432 postgres:16-alpine
pip install -r requirements.txt pytest && PYTHONPATH=src python -m pytest -q     # no key needed
python evals/run.py                                                               # real models; needs the key
```

## WhatsApp

It stays off until the four WhatsApp values in `.env.example` are set. Point the webhook of your Meta app at `/whatsapp/webhook`, list the numbers that may use it in `WHATSAPP_ALLOWED` (empty means nobody), then connect people who agreed to it, with their numbers typed by you and stored only in your database:

`python -m saathi.app.connect sample/gym.yaml suresh=<number> fitworld=<number>`

## The admin panel

At `/admin`. People sign in with their WhatsApp number and a 6-digit code: no passwords. Only numbers in `WHATSAPP_ALLOWED` that belong to somebody in the place get one, and the page never says which numbers it knows. Staff see their own reports; managers see what is stuck, read a reminder before it goes to the vendor, and close repairs. On the People page an admin can change names, languages, roles, vendors' consent and WhatsApp numbers: only numbers on the approved list, and only an owner changes an admin. Its questions are the same drafts as in the chat, so a yes in one place settles it in both.

It is written in Next.js in `web/`, and served as plain files by the Python app. For the code, name your approved Meta "authentication" template in `WHATSAPP_OTP_TEMPLATE`. Without one, a code only reaches people who wrote in the last 24 hours.

On a thing's page, a manager can add its bill as a PDF or a photo. With `SARVAM_FLOW_ID` naming a Sarvam Document AI workflow that gives `purchase_invoice_*` fields, the date, seller, bill number, price, model and serial number are filled in to check; nothing is saved until the manager presses Save. Sarvam keeps the files its workflows read.

## What is built

- **Repairs, start to finish:** the report, the vendor's day, "is it working now?", and closing with what it cost, on a web page and in the terminal. A report made by mistake can be cancelled, and the vendor is told not to come.
- **Cover:** warranty, then AMC. A manager can also ask a vendor about something with neither, and is told it may be charged.
- **Renewals:** 30, 7 and 1 days before a warranty or AMC ends, a manager is asked whether to ask the vendor.
- **Adding things:** by telling it in a chat or the panel, or by a photo of the warranty card or AMC paper, with a manager's yes.
- **Asset checks:** an admin starts a check of everything, one category or one place. Anyone signed in marks each thing as here, moved, not found or damaged. Damaged opens the usual repair question; a new place is saved only when an admin says so. The result can be downloaded as a CSV.
- **Retiring things:** an admin says in the chat or the panel that something was sold, scrapped, given away or lost. It leaves the list, its history and tag stay, and it can be brought back.
- **Guidance:** written answers (one at a time or from a CSV file) and documents (PDF, text or Markdown) added on the panel's Guidance page.
- **Voice:** reporting a fault and naming a visit day by talking.
- **WhatsApp:** text works with a real number.
- **Admin panel:** sign-in, with Home, Assets, Checks, Repairs, People and Guidance pages. An admin can correct a thing's name, place, category and keeper. On Guidance an admin can drop in a document and try a question to see what would be found.

## What does not work yet

- WhatsApp voice notes are built but not yet tried on WhatsApp.
- There is no telephone number for calls in or out.
- People and vendors can be changed in the panel, not yet added or removed there. There are no report pages.
- Asset checks are done in the panel, not yet by chat. There are no QR labels.
- Reminders for regular service, purchase requests and book value are not built.
- The fine print of a warranty paper is not searched: its dates, parts and exclusions are kept.

## Progress

[Day by day](docs/PROGRESS.md), with the [60-second trailer](https://github.com/kamaljaiswal/getsaathi/releases/download/day-1/Saathi-trailer.mp4).

## How it was made

This code was written from 25 December 2026. An earlier private prototype gave the design and the lessons.

Copyright (c) 2026. All rights reserved: see [LICENSE](LICENSE).
