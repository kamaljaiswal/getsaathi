<p align="center">
  <img src="src/saathi/app/page/mark.svg" width="84" alt="The Asset Saathi icon: a price tag that is also a chat bubble, with a tick" />
</p>

<h1 align="center">Asset Saathi</h1>

<p align="center"><b>Every Asset. Every Task. Taken Care Of.</b></p>

<p align="center">Asset Saathi looks after the things a business owns, from the day they are bought to the day they go:<br/>
records, warranties, contracts, repairs, vendors, checks and costs.<br/>
Every day someone says "I'll call them tomorrow". Here, one message and your yes are enough, and the vendor is told.</p>

<p align="center">
  Say what is broken, in your own language. Saathi finds the machine, checks who must repair it,<br/>
  and tells the right vendor once you say yes.<br/>
  Built on Sarvam for the <b>Stop Procrastinating</b> track of the Sarvam Year-End Hackathon 2026.
</p>

<p align="center">
  ▶ <b>Watch this first:</b> <a href="https://youtu.be/WiSCEqj4toI">one repair on real WhatsApp, two phones (2:44)</a>
</p>

<p align="center">
  <a href="https://getsaathi.azure.synergon.ai/simulation"><b>Open the live demo →</b></a> ·
  <a href="https://youtu.be/WiSCEqj4toI"><b>Watch it on WhatsApp (2:44)</b></a>, also in <a href="https://youtu.be/GGYe5xZwhS8">हिन्दी</a> and <a href="https://youtu.be/f62Vb1D398Q">বাংলা</a> ·
  <a href="https://youtu.be/tiOqcRgVvv4"><b>Voice flow, end to end (1:52)</b></a> ·
  Full web demo (3:34): <a href="https://youtu.be/lA6TkGrjWRs">English</a>, <a href="https://youtu.be/hmHaWWqGoaA">हिन्दी</a> ·
  <a href="#one-gym-from-start-to-finish">The gym</a> ·
  <a href="#tested-on-real-phones">Real test</a> ·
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
  <a href="https://getsaathi.azure.synergon.ai/simulation"><img src="docs/images/simulation.png" width="860" alt="The simulation. On the left phone Ravi reports a treadmill in Kannada, on the right phone FitWorld, the vendor, says in Hindi when they come. Between them, each step is one plain line, and an opened step shows the agent, the memory and the tool behind it." /></a>
</p>

<p align="center"><sub>The simulation: one repair, both phones, and what the agents do in between. The gym, its people and its vendors are made up.</sub></p>

## The problem

A treadmill stops. Somebody means to call the vendor. Nobody knows if the warranty is still on, or where the card is. A week later it is still broken, or the place has paid for a repair that was free.

Most places keep repairs and warranties in memory, WhatsApp groups and paper. So the call is put off, and the record is never up to date.

## One gym, from start to finish

Our example is **Pragati Gym**, a made-up gym with 18 assets: treadmills, exercise bikes, a cable machine, the hall AC, a water purifier, lockers and more. Five parties use one WhatsApp number:

- **Suresh**, owner and admin, approves and sees the costs.
- **Ravi**, maintenance staff, reports what is broken. He never sees costs.
- **FitWorld** repairs the machines, and **CoolCare** the AC. **BikeMitra** has no contract, but knows the exercise bikes. They answer in their own chat.

| What happens | Often, by hand | With Asset Saathi | Who does the work |
|---|---|---|---|
| **A new treadmill arrives** | The warranty card goes into a drawer | Suresh sends a photo of the card. It is read, shown to him, and saved after one yes | Document AI, Records agent |
| **A treadmill breaks** | A line in a register, then a search for the card | Ravi says so in Kannada. The right machine and its warranty are found, and FitWorld is asked for a day | Service agent; code decides who pays |
| **The vendor does not answer** | Call, call again, explain it all once more | After four hours FitWorld is reminded by itself. After four more, Suresh hears of it and is offered BikeMitra, who repaired that bike before. One yes, and they are asked | Code keeps the time; no agent needed |
| **Ravi's hands are full** | He asks Suresh, who calls FitWorld | He calls from the page and asks | Voice agent |
| **The AC contract is ending** | They notice when the hall gets hot | 30, 7 and 1 days before, Suresh is asked whether to write to CoolCare | Code finds the date; no agent needed |
| **"How was the week?"** | Bills added up on a Sunday evening, or not at all | One tap, or by itself every Monday: a PDF with the gym's name, logo and colour | Report agent writes the words; code counts and checks |
| **"What did repairs cost this year?"** | Adding up old bills | One question. Staff do not get the answer | General agent; code adds it up |

**Preventive maintenance is a start.** A thing can have a regular service schedule, and the admin gets a WhatsApp reminder when it is due. No vendor is asked for a visit day.

### The same agents in another industry

Nothing in the code knows what a gym is, and a [test](tests/test_architecture.py) keeps it so. A place is one file with its assets, people and vendors. The simulation has two: [the gym](sample/gym.yaml) and [an office](sample/office.yaml) with laptops and a printer. These are examples of what others could write:

| Place | The message | What it needs to know |
|---|---|---|
| Hospital | "the patient monitor in ward 2 shows no display" | who services it, and until when |
| Factory | "the compressor is losing pressure" | which contract covers it |
| Hotel | "the geyser in room 204 is not heating" | which of forty geysers it is |
| School | "the projector in class 8 is blurred" | whether the lamp is under warranty |

We have tried only the gym and the office. A hospital or a factory may also have rules of its own to follow, and those are not built.

## What Saathi does

**It turns "tomorrow" into one message.** Here Ravi, who works at a gym, writes in English and answers in Kannada:

> **Ravi:** treadmill is not starting<br/>
> **Saathi:** Which one: Treadmill 1 (T1, RunWell R7) by the window, Treadmill 2 (T2, RunWell R7) in the middle or Treadmill 3 (T3, RunWell R9) near the door?<br/>
> **Ravi:** mooru *(three)*<br/>
> **Saathi:** Treadmill 3: not starting. It is near the door. It is under FitWorld's warranty until 30 June 2027, except the belt. Shall I tell FitWorld?<br/>
> **Ravi:** haudu *(yes)*<br/>
> **Saathi:** Done. I have told FitWorld.

Then it follows the repair to the end, so nobody has to remember it.

| | |
|---|---|
| **Repairs, start to finish** | The report, the vendor's day, "is it working now?", and closing with what it cost. A report made by mistake can be cancelled, and the vendor is told not to come. |
| **Nobody has to chase the vendor** | A vendor who names no day is reminded once, after four hours, or after one if you said it is urgent. If that brings no day either, the admin hears of it and decides. Messages go out only in the daytime. |
| **Who pays** | Warranty first, then AMC (a yearly service contract). With neither, a manager can still ask a vendor, and is told it may be charged. |
| **Reminders before cover ends** | 30, 7 and 1 days before, a manager is asked whether to write to the vendor. |
| **A photo instead of a form** | Send the warranty card or AMC paper. Saathi reads it, and a manager says yes before it is saved. |
| **One page for each asset** | Cover, details, serial number, cost, and one history from the day it was bought to the day it left. |
| **Questions about money** | "How much did we spend on repairs this year?" Code counts, never the model. Staff never see money. |
| **A weekly report** | What broke, what was fixed, what it cost, how many voice calls came in and what needs you, as a PDF in your own brand. It is made while you carry on, and waits in the admin panel to view and download. |
| **Asset checks** | Mark each thing as here, moved, not found or damaged, and download the result as a CSV. |
| **Retiring** | Sold, scrapped, given away or lost. It leaves the list, its history stays, and it can be brought back. |
| **Your own guidance** | Add answers and documents (PDF, text or Markdown). Saathi answers from them. |

## Screens

<table>
  <tr>
    <td width="50%" valign="top"><img src="docs/images/panel-home.png" alt="The admin panel's Home page: 18 assets, 1 open repair, 1 cover ending in 30 days, what is coming up including services due, and what was paid for repairs" /><br/><sub><b>Admin panel, Home</b><br/>What needs you, what is coming up, and what was paid</sub></td>
    <td width="50%" valign="top"><img src="docs/images/panel-asset.png" alt="The page of Treadmill 3: call FitWorld first, its age, faults and repair spend, the visit that is booked, what the warranty covers, its regular service, its history, its documents and what is still missing" /><br/><sub><b>One asset</b><br/>Who to call first, what is covered, its service, history and documents</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/images/panel-reports.png" alt="The admin panel's Reports page: the report for 23 to 29 December 2026 is ready to review, with View and Download, and below it the brand kit with name, colour, logo and a line at the bottom" /><br/><sub><b>Weekly reports</b><br/>Each report to view or download, and the brand kit that every new one wears</sub></td>
  </tr>
</table>

## Tested on real phones

The simulation needs no phone. We also ran the gym on **real WhatsApp, with two phones**: one for the admin and one for the vendor. The gym and FitWorld are made up; the phones, the messages and the agents are real.

<p align="center">
  <a href="https://youtu.be/WiSCEqj4toI"><img src="docs/images/whatsapp-hindi.png" width="860" alt="A frame of our demo video. On WhatsApp, a voice note says treadmill 3 is not working. Saathi answers in Hindi that it is under FitWorld's warranty until 27 June 2027, except the belt, and asks whether to tell FitWorld, with Yes and No buttons." /></a><br/>
  <sub><b><a href="https://youtu.be/WiSCEqj4toI">Watch the whole repair, on two phones (2:44)</a></b></sub>
</p>

These are screenshots of one repair on 26 December 2026:

<table>
  <tr>
    <td width="50%" valign="top"><b>1. FitWorld is asked, 3:00 pm</b><br/><sub>Vendor's phone. In Hindi: "This is from Pragati Gym. Treadmill 3, near the door, needs a repair: not working. Which day can you come?"</sub><br/><br/><img src="docs/images/real-1-asked.png" alt="WhatsApp on the vendor's phone: the request to repair Treadmill 3, in Hindi" /></td>
    <td width="50%" valign="top"><b>2. The day is read back, 3:02 pm</b><br/><sub>Vendor's phone. "You will come on Saturday, 26 December at 4 pm. Is that right?" Only after the yes is the gym told.</sub><br/><br/><img src="docs/images/real-2-day.png" alt="WhatsApp on the vendor's phone: the vendor answers Yes to the day, and gets: Thank you. I have told them." /></td>
  </tr>
  <tr>
    <td valign="top"><b>3. A one-second voice note, 3:03 pm</b><br/><sub>Vendor's phone. FitWorld says that it is done. Saathi checks, in Bengali: "Treadmill 3 of Pragati Gym has been repaired. Yes, right?"</sub><br/><br/><img src="docs/images/real-3-done.png" alt="WhatsApp on the vendor's phone: a voice note, the question in Bengali whether Treadmill 3 is repaired, and the answer yes" /></td>
    <td valign="top"><b>4. The admin hears both, 3:02 and 3:04 pm</b><br/><sub>Admin's phone. In Hindi: FitWorld comes at 4 pm. Then: FitWorld says that it works, it is under their warranty, did they charge anything? "I will close it after your answer."</sub><br/><br/><img src="docs/images/real-4-admin.png" alt="WhatsApp on the admin's phone: the day of the visit, then the question whether FitWorld charged anything, in Hindi" /></td>
  </tr>
</table>

<details>
<summary><b>Another talk: what it all cost, and what has no cover</b></summary>
<br/>

<img src="docs/images/real-5-cost.png" width="420" alt="WhatsApp on the admin's phone: Total cost, answered with Rs 914,800, and a list of the 11 assets without a warranty or yearly contract" />

</details>

<sub>The chat is called "HisabAI" because it runs on our own existing WhatsApp Business account, which carries that name. We cut the pictures to the messages and covered a profile photo.</sub>

**Who can use what today**

| | Open to |
|---|---|
| [Simulation](https://getsaathi.azure.synergon.ai/simulation) | everyone, without an account |
| Admin panel, with the made-up records of your simulation | everyone, from the **Admin panel** button |
| Real WhatsApp, and signing in to the panel | **live now, for whitelisted numbers.** There is no self sign-up yet |

> **Note:** real WhatsApp works only with whitelisted numbers on our own WhatsApp Business account (WABA). For this hackathon we used our own numbers to evaluate it end to end. Everyone else can try the same flow in the simulation, without an account.

## Try it in two minutes

Open the **[live demo](https://getsaathi.azure.synergon.ai/simulation)**. You play everybody. Nothing can reach a real phone, and your copy is deleted after 24 hours.

1. Press **Start**. The first story is **A machine breaks**. The others are under **More situations**.
2. Tap the button that glows in the phone. The agents answer for real, so it takes a few seconds. The line above the phones always says what to do.
3. Watch the **Saathi Harness**: one plain line for each step, such as "Found: Treadmill 3, covered by FitWorld warranty". Tap a line to see which agent, tool, memory or rule was behind it.
4. Go on when the other phone's button glows: now you are the vendor.

On a phone, the chat fills the screen, and you switch between the two people and Harness at the top. Below the simulation the page says what Asset Saathi is; tap a word there to see what it does.

<p align="center">
  <img src="docs/images/simulation-intro.png" width="860" alt="The top of the page: Something broke? Send one message. Three steps, a Start button, and below them the first story, A machine breaks, with Ravi's phone and the Saathi Harness" /><br/>
  <sub>The first screen: what it is for in three steps, and the simulation is ready to start.</sub>
</p>

<p align="center">
  <img src="docs/images/simulation-phone.png" width="860" alt="The simulation on a phone, four screens: the start page; Suresh's chat with the first suggestion; after FitWorld stayed silent, BikeMitra gives a day and is asked to confirm it; and the steps in the Saathi Harness" /><br/>
  <sub>The same on a phone: one screen at a time, with what to do always at the top.</sub>
</p>

<details>
<summary><b>What the page says about Asset Saathi</b></summary>
<br/>

<img src="docs/images/simulation-about.png" width="860" alt="What is Asset Saathi? One message, your yes, the vendor is told. Beside it a word cloud, and below it five sayings from a shop, a clinic, a factory, an office and a fitness centre" />

</details>

<p align="center">
  <a href="https://getsaathi.azure.synergon.ai/simulation"><img src="docs/images/simulation-card.png" width="860" alt="The simulation after a photo of a warranty card: Treadmill 4 is on record, with its warranty until 4 December 2028" /></a><br/>
  <sub>A photo of a warranty card became a record. "By hand" below it is our example, not a measurement.</sub>
</p>

<p align="center">
  <a href="https://getsaathi.azure.synergon.ai/simulation"><img src="docs/images/simulation-voice-note.png" width="860" alt="The simulation after a voice note from Ravi: the words Treadmill 3 is not working, then the answer that it is under FitWorld's warranty, except the belt, with Hear it, Yes and No" /></a><br/>
  <sub>Say it instead of typing. The voice note becomes words, the machine and its warranty are found, and nothing is sent before a yes.<br/><b><a href="https://youtu.be/g2d39Bdgv7I">A real voice note on WhatsApp (0:19)</a></b></sub>
</p>

Three more things that can happen at the gym. Click a picture to see it larger:

<table>
  <tr>
    <td width="33%" valign="top"><a href="docs/images/simulation-silent.png"><img src="docs/images/simulation-silent.png" alt="The simulation: FitWorld gave no day, was reminded by itself, and then Suresh said yes to BikeMitra, who comes tomorrow at 10" /></a><br/><sub><b>The vendor is silent</b><br/>FitWorld is reminded by itself. Still no day, so Suresh says yes to BikeMitra</sub></td>
    <td width="33%" valign="top"><a href="docs/images/simulation-call.png"><img src="docs/images/simulation-call.png" alt="The simulation: an example call, with the talk between Ravi and Saathi written out" /></a><br/><sub><b>Calling instead</b><br/>Ravi calls when his hands are full. This is the example for people without a microphone; with one, you talk to the voice agent</sub></td>
    <td width="33%" valign="top"><a href="docs/images/simulation-contract.png"><img src="docs/images/simulation-contract.png" alt="The simulation: the AMC of the hall AC ends in 7 days, Suresh says yes, and CoolCare is asked for the price" /></a><br/><sub><b>A contract ends</b><br/>Seven days before, Suresh is asked. After his yes, CoolCare is asked what a renewal costs</sub></td>
  </tr>
</table>

You can also write your own words, send a photo, record a voice note, or press **Call** to talk to the voice agent. Some things to try:

- As **Ravi**: `burning smell from treadmill 2`. A warning comes before anything else.
- As **Ravi**: `treadmill is not starting`. It asks which one. Answer `the third`.
- As **FitWorld**, after a repair was reported to them: `kaam ho gaya` ("the work is done").
- As **Suresh**: `should we repair or replace treadmill 1?` Every number in the answer comes from the records.
- Answer **No**, and see that nothing is saved or sent.

**Why simulate at all?** In real life you hold one phone. Here you see both sides and what happens in between, nobody real is disturbed, and a week of waiting fits in a few taps.

More real talks, with every reply and the gaps we found, are in [docs/SCENARIOS.md](docs/SCENARIOS.md).

## How Sarvam is used

Every AI model in Saathi is called through Sarvam. The rest is ordinary code: who may do what, who pays, dates and sums.

**One voice note, step by step.** Ravi says in Kannada that a treadmill is not starting:

```mermaid
flowchart LR
  A[Voice note] --> B["<b>Saaras</b><br>speech to words"] --> C["<b>Prism</b><br>which agent? any danger?"]
  C --> D["<b>sarvam-105b</b><br>Service agent picks the tool"] --> E[Code: which machine,<br>who pays] --> F["<b>Mayura</b><br>the answer in Kannada"]
  F --> G[Ravi says yes] --> H[FitWorld is asked]
```

| Where you meet it | Sarvam product | Model or API the code calls | Code |
|---|---|---|---|
| **You speak** a voice note of up to 30 seconds, on WhatsApp or in the simulation | Saaras, speech to text | `saaras:v4` | [speech.py](src/agentkit/sarvam/speech.py) |
| **The right agent answers.** It also sees when you correct it, and watches for danger | Token Factory, Decisions API | `sarvam-prism`, with `clef` if it fails, on `/v2/systemone` | [router.py](src/agentkit/sarvam/router.py) |
| **It understands and picks a tool:** Service and Records agents | Token Factory, chat | `sarvam-105b` | [chat.py](src/agentkit/sarvam/chat.py) |
| **It answers questions:** General agent. If one chat model is busy or stuck, the other answers | Token Factory, chat | `deepseekv4.1-flash-1214` | [chat.py](src/agentkit/sarvam/chat.py) |
| **It answers in your language,** thirteen Indian ones, in the letters you write in | Mayura and Sarvam-Translate | `mayura:v1`; `sarvam-translate:v1` for Urdu, Assamese and Nepali | [translate.py](src/agentkit/sarvam/translate.py) |
| **You hear the answer:** off until an admin switches it on in the panel; then, after a voice note, tap **Hear it** in the simulation, or get an audio message after the text on WhatsApp | Bulbul, text to speech | `bulbul:v4-flash` | [aloud.py](src/agentkit/sarvam/aloud.py) |
| **You send a photo** of a warranty card or AMC paper | Document AI | extract jobs | [documents.py](src/agentkit/sarvam/documents.py) |
| **You add a bill** in the admin panel | Document AI | a workflow, when one is named in `.env` | [flow.py](src/agentkit/sarvam/flow.py) |
| **It finds a rule** in the documents an admin added | Token Factory, embeddings | `embeddinggemma-2`, on `/v2/embeddings` | [embed.py](src/agentkit/sarvam/embed.py) |
| **You ask for the weekly report** in the admin panel or the simulation | Managed Agents | an agent of our own on `deepseekv4.1-flash-1017`, with `sarvam-105b` in reserve | [managed.py](src/agentkit/sarvam/managed.py), [the agent's files](src/saathi/modules/reports/agent) |
| **You call** and talk | Voice agents | Sarvam's voice agent service, with our own tools | [calls.py](src/saathi/app/calls.py), [voice/AGENT.md](voice/AGENT.md) |

We compared seven model settings of Token Factory on the same questions before each agent got its model.

### A managed agent, inside our harness

The chat agents run in our own app. The **Report agent** is different: Sarvam runs it, in a closed computer of its own, and it works for a minute or two without us waiting. Because we do not see each of its steps, our code stands before and after it:

```mermaid
flowchart LR
  A[Admin taps,<br>or Monday morning] --> B[Our code counts<br>the week] --> C["<b>Report agent</b><br>Sarvam Managed Agents<br>writes the words, runs our template"]
  C --> D{Our code checks<br>the finished PDF}
  D -- passed --> E[Ready to review<br>in the admin panel]
  D -- "wrong: made again,<br>3 tries at most" --> C
```

- **Code counts, the agent writes.** The tables and charts are drawn from our figures by a [fixed template](src/saathi/modules/reports/agent/make_report.py). The agent writes only the headline, the summary and what needs you.
- **Every number is checked.** A number that is not among our figures, a count written in letters, a missing asset or the word "safe" stops the report, and it is made again. After three tries it is not shown at all. The check finds numbers we never gave; it cannot tell when a right number stands in a wrong sentence, so a person still reads it.
- **It gets little and keeps nothing.** Two files go to it: the figures, and the brand of the place. No list of staff and no phone numbers, though what people wrote about a fault is included. The session is deleted at Sarvam afterwards.
- **It has one tool,** its closed computer. Web search, schedules and helpers of its own are off.
- **Your brand kit.** Name, logo, colour and a line at the bottom are set on the Reports page. A colour that cannot be read on white is refused.

- **A silent agent does not block it.** In our tests one run in eight stopped answering. After two minutes a new try begins.

To see it, open the simulation and pick **The week on one page**:

<p align="center"><img src="docs/images/simulation-report.png" width="860" alt="The simulation: Suresh asked for the weekly report. In the middle, each step: our code counts, two files go to the agent, the Report agent works at Sarvam, the finished PDF is checked. On the right, the figures our code counted" /></p>

### Sarvam around the project

| Step | Sarvam product | What came out of it |
|---|---|---|
| **Research** before the code | CoWork | the [article](https://www.linkedin.com/pulse/beyond-asset-tracking-how-multi-agent-ai-can-kamal-jaiswal-eddwc/) on multi-agent AI and the asset lifecycle, and [the rest of the research](#the-research-behind-it) |
| **Articles, posts and infographics** | CoWork | two LinkedIn articles, [Beyond Asset Tracking](https://www.linkedin.com/pulse/beyond-asset-tracking-how-multi-agent-ai-can-kamal-jaiswal-eddwc/) and [The Asset Record Nobody Keeps](https://www.linkedin.com/pulse/asset-record-nobody-keeps-kamal-jaiswal-nqkic/), and a [post](https://lnkd.in/p/gDeyzf2B), with drafts and pictures for social media |
| **Videos** in more than one language | Content Studio, Dubbing | the WhatsApp demo in [Hindi](https://youtu.be/GGYe5xZwhS8) and [Bengali](https://youtu.be/f62Vb1D398Q), and the full web demo in [Hindi](https://youtu.be/hmHaWWqGoaA), all dubbed from English. The new story video is out in [Bengali](https://youtu.be/fb5_k_Xp0bc) |

**What CoWork made for this project**

<table>
  <tr>
    <td width="60%" valign="top"><img src="docs/images/cowork-post.png" alt="A social media picture made with Sarvam CoWork: Every asset has a lifecycle. Every stage needs a record. It shows eight stages of asset management and two loops, repair and checking" /><br/><sub><b>A picture for social media.</b> It shows asset management in general. What Saathi does today is under <a href="#the-research-behind-it">the research</a>.</sub></td>
    <td width="40%" valign="top"><img src="docs/images/cowork.png" alt="The list of outputs in Sarvam CoWork: LinkedIn articles, infographics, social media posts and a sketch of the simulation page" /><br/><sub><b>Its list of outputs:</b> articles, infographics and posts</sub></td>
  </tr>
</table>

**Our videos, and what Content Studio dubbed**

The latest is our story video, from English into Hindi, Bengali and Kannada. This picture was taken on 28 December, while the dubbing was running; the Bengali version is linked below:

<img src="docs/images/content-studio-story.png" width="860" alt="The Dubbing page of Sarvam Content Studio on 28 December: Asset Saathi Story Final, in English, being dubbed into Hindi, Bengali and Kannada, all three in progress" />

The two demo videos before it, each in Hindi and Bengali:

<img src="docs/images/content-studio.png" width="860" alt="The Dubbing page of Sarvam Content Studio: two English demo videos, each dubbed into Hindi and Bengali, all completed" />

| Video on YouTube | Length | Watch |
|---|---|---|
| Chat flow: our story video, one repair on two phones | 1:23 | [বাংলা](https://youtu.be/fb5_k_Xp0bc) |
| Voice flow: five steps, and nothing is saved without a yes | 1:52 | [Watch](https://youtu.be/tiOqcRgVvv4) |
| A real voice note on WhatsApp | 0:19 | [Watch](https://youtu.be/g2d39Bdgv7I) |
| The real WhatsApp test, on two phones | 2:44 | [English](https://youtu.be/WiSCEqj4toI) · [हिन्दी](https://youtu.be/GGYe5xZwhS8) · [বাংলা](https://youtu.be/f62Vb1D398Q) |
| Full web demo | 3:34 | [English](https://youtu.be/lA6TkGrjWRs) · [हिन्दी](https://youtu.be/hmHaWWqGoaA) |
| Asset Saathi in a minute | 1:00 | [Watch](https://youtu.be/UxE4FHJqgiQ) |
| Saaras in 15 seconds | 0:15 | [Watch](https://youtu.be/voSlHbugzfU) |

## How it works

**AI understands. Code decides.** The agents work inside a **harness**: the code around the models that decides what an agent sees, which tools it gets, and what may really happen. This is the picture on the [simulation page](https://getsaathi.azure.synergon.ai/simulation), with one message of the gym in every layer. All of it is built and running:

<p align="center"><img src="docs/images/harness.png" width="860" alt="The layers of Asset Saathi, from top to bottom: channels, guardrails in, orchestrator, AI agents, tools over MCP, guardrails out, and memory. Under each layer is what happens there with Ravi's message that the treadmill near the door is not starting" /></p>

| Layer | What it does | Code |
|---|---|---|
| **Guardrails in** | Finds the person's role, warns of danger, and reads a yes or no without an agent | [steps.py](src/saathi/app/steps.py) |
| **Orchestrator** | Picks the agent, hands over between agents, and sets limits: 4 model calls and 25 seconds for each agent, with a second model in reserve | [graph.py](src/agentkit/graph.py), [agent.py](src/agentkit/agent.py) |
| **AI agents** | Service, Records and General in chat; a Sarvam voice agent on calls; a Sarvam managed agent for the weekly report | [agents](src/saathi/app/agents), [voice](voice/AGENT.md), [report](src/saathi/modules/reports/agent) |
| **Tools, over MCP** | One server for the chat agents. It checks the role at each use, and hides what is not allowed | [mcp](src/agentkit/mcp) |
| **Guardrails out** | Drafts that wait for a yes, who pays, no false "done" or "safe", no number or date that nobody gave, and no report with a number we did not count | [drafts.py](src/agentkit/drafts.py), [truth.py](src/saathi/app/truth.py), [replies.py](src/saathi/app/replies.py), [reports](src/saathi/modules/reports/rules.py) |
| **Memory** | The talk, the person and the records. The database keeps each place apart | [memory.py](src/agentkit/memory.py), [storage](src/agentkit/storage) |

The same path as a flow:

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
- **An agent's words are checked before they go out.** A false "done", "it is safe", or a number or date that no tool gave is held back. The agent is told why and gets one more try; if that is wrong too, the person reads that the answer was not sure. Numbers written as words are not checked, and calls do not have this check.
- **Danger comes first.** Smoke, sparks or somebody hurt: a warning goes out before anything else. For somebody shut in a lift, or a patient on a machine, the advice is a different one.
- **A silent vendor is not forgotten.** Code keeps the time, not a model: one reminder, then the admin decides.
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

Staff and managers can ask what is on record and report a fault by talking. A manager can also have a vendor asked to repair it. A vendor can name a day, say they cannot come, or say the number is wrong. It runs on a Sarvam voice agent, set up as in [voice/AGENT.md](voice/AGENT.md).

- **Who is calling comes from our records,** from the phone number or the chat the call button was pressed in, never from what is said.
- **The agent has a few narrow tools,** each needing our key. After the first, each also needs a short-lived signed pass for that one caller.
- **A new fault takes two steps.** The server first returns the question to ask and saves nothing. It saves only on a second call that carries that question's signed slip and a yes.
- **A vendor's visit day takes the same two steps.** The server works out the day and hour and returns the question; it saves only with that question's signed slip and a yes. "I cannot come" is still saved in one step.
- **Asking a vendor takes the same two steps.** The manager hears the message, and it is sent only with that question's signed slip and a yes.
- **The agent cannot say yes for anybody.** A yes that comes within five seconds of its question is not taken: the question is put again. Every voice save is logged.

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

- WhatsApp lets us write freely only within 24 hours of a person's last message. If a reminder to a vendor cannot be delivered, the admin is told to call.
- WhatsApp is open only to numbers on an approved list. Voice notes there have been tried in English and Hindi, not yet in every language.
- There is no telephone number for calls in or out.
- Spoken replies on WhatsApp are built, but not yet tried on a real phone. Bulbul has voices for eleven of the languages: not Urdu, Assamese or Nepali.
- People and vendors can be changed in the panel, not yet added or removed there.
- The weekly report is in English and only as a PDF. It is not sent by email or WhatsApp.
- Asset checks are done in the panel, not yet by chat. There are no QR labels.
- A regular service is set and marked done in the panel, not yet by chat or call.
- Purchase requests and book value are not built.
- The fine print of a warranty paper is not searched: its dates, parts and exclusions are kept.

**Where data goes:** what people write, their voice notes, photos of papers, and bills added in the admin panel (when a workflow is set) are sent to Sarvam to be understood. A reply that is read aloud is sent too, without phone numbers; on WhatsApp its sound then goes through Meta, like every message there. For a weekly report, its figures and your brand kit are sent. Sarvam keeps the files its workflows read. Records are kept in your own Postgres database. The sound of a voice note is not kept there, only its words.

**Planned next for reports,** not built: a monthly report, the figures as an Excel file, slides, and other languages.

## Run it yourself

You need Docker and a [Sarvam API key](https://dashboard.sarvam.ai).

```bash
git clone https://github.com/kamaljaiswal/getsaathi.git && cd getsaathi
cp .env.example .env          # put your key in .env
docker compose up --build     # then open http://localhost:8000/simulation
```

Prefer a terminal? `docker compose run --rm --build app python -m saathi.app.chat`, then `ravi> treadmill is not starting`.

Everything else is optional: the admin panel, WhatsApp, voice calls, reading bills, weekly reports, and your own kind of place, which needs one file and no code. See **[docs/SETUP.md](docs/SETUP.md)**.

## Project structure

```text
src/agentkit/         the reusable part: agents, MCP server, queue, sign-in, WhatsApp, Sarvam
src/saathi/app/       the app: chat steps, web pages, panel API, voice tools
src/saathi/app/agents/    one YAML file for each agent, and the rules they share
src/saathi/modules/   one folder for each subject:
    people  vendors  assets  cover  complaints  checks  guidance  retire  stats  reports
web/                  the admin panel, in Next.js
voice/                how the Sarvam voice agent is set up
sample/               made-up places to try
evals/                messages and whole talks that test the real models
tests/                automated tests, no key needed
docs/                 set-up, how the parts fit together, and progress
```

The rules between these parts are in [docs/CONTRACT.md](docs/CONTRACT.md). Sixteen real talks, who answered each message, and what is still missing are in [docs/SCENARIOS.md](docs/SCENARIOS.md).

## Development

### Adding an agent or a module

- **An agent** is one file in `src/saathi/app/agents`: its name, what it is for, its tools, its skills and its prompt. The router and the other agents learn of it from that file. One agent says `takes: [unsure]` and one `takes: [danger]`.
- **A module** is one folder in `src/saathi/modules` with a `MODULE`: its tables, tools, skills and the changes it can make. Nothing else lists it.

The app does not start if a file names a tool that is not there, or a tool does not say who may use it.

### Tests

```bash
docker run -d --name getsaathi-test-db -e POSTGRES_PASSWORD=test -p 127.0.0.1:55440:5432 postgres:16-alpine
pip install -r requirements.txt pytest && PYTHONPATH=src python -m pytest -q     # no key needed
python evals/run.py                                                               # real models, 130 messages; needs the key
python evals/talks.py                                                             # real models, 13 whole talks
```

## The research behind it

The research was done with Sarvam CoWork:

- Article: [Beyond Asset Tracking: How Multi-Agent AI Can Transform Asset Lifecycle Management](https://www.linkedin.com/pulse/beyond-asset-tracking-how-multi-agent-ai-can-kamal-jaiswal-eddwc/)
- Article: [The Asset Record Nobody Keeps](https://www.linkedin.com/pulse/asset-record-nobody-keeps-kamal-jaiswal-nqkic/)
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
