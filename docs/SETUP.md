# Setting up the rest

How to start Saathi is in the [README](../README.md#run-it-yourself).

Only the Sarvam key is needed to try Saathi. Everything below is optional, and its settings go in `.env`, which is never committed.

## Admin panel

At `/admin`. People sign in with their WhatsApp number and a 6-digit code: no passwords. Only numbers in `WHATSAPP_ALLOWED` that belong to somebody in the place get one, and the page never says which numbers it knows. Staff see their own reports; managers see what is stuck, read a reminder before it goes to the vendor, and close repairs. On the People page an admin can change names, languages, roles, vendors' consent and WhatsApp numbers: only numbers on the approved list, and only an owner changes an admin. Its questions are the same drafts as in the chat, so a yes in one place settles it in both.

It is written in Next.js in `web/`, and served as plain files by the Python app. For the code, name your approved Meta "authentication" template in `WHATSAPP_OTP_TEMPLATE`. Without one, a code only reaches people who wrote in the last 24 hours.

## WhatsApp

It stays off until the four WhatsApp values in `.env.example` are set. Point the webhook of your Meta app at `/whatsapp/webhook`, list the numbers that may use it in `WHATSAPP_ALLOWED` (empty means nobody), then connect people who agreed to it, with their numbers typed by you and stored only in your database:

`python -m saathi.app.connect sample/gym.yaml suresh=<number> fitworld=<number>`

## Voice calls

The **Call** button in the simulation appears once the voice lines in `.env` are filled. The agent reaches its tools over the internet, so they need a public `https` address. A real phone line is not connected. The set-up is in [voice/AGENT.md](../voice/AGENT.md).

## Reading bills

On a thing's page, a manager can add its bill as a PDF or a photo. With `SARVAM_FLOW_ID` naming a Sarvam Document AI workflow that gives `purchase_invoice_*` fields, the date, seller, bill number, price, model and serial number are filled in to check. The file is kept at once; the details are saved when the manager presses Save. Sarvam keeps the files its workflows read.

## Weekly reports

They need a managed agent in your own Sarvam account. This makes it from the files in `src/saathi/modules/reports/agent`, and prints the line for `.env`:

`SARVAM_API_KEY=... python scripts/report_agent.py`

After a change to those files, run it again with the agent's id at the end: it gets them as a new version. Without `SARVAM_REPORT_AGENT_ID` the Reports page says that reports are not set up. Each report costs a run of the agent, so a place may make 10 a day, a made-up place 3, and all made-up places together 40. The report that starts by itself on Mondays is off until an admin turns it on in the brand kit.

## Your own kind of place

**Another kind of place** is one more file in `sample/`, and no code. Compare `sample/gym.yaml` with `sample/office.yaml`, then run the chat with `office` at the end. Under `manner` it says how Saathi speaks there: `thing` (what one of its things is called), `tone`, and `examples` of what people write. These change words only, never a rule or who may do what.

Each made-up place is one file in `sample/`. Its things can be written there, or in a CSV beside it named as `assets: file.csv`; [sample/gym-assets.csv](../sample/gym-assets.csv) is one, and another kind of thing needs only another file with the same columns. One row is one thing with its warranty or AMC, if it has one. The `..._days` columns count from the day the place is loaded (-400 is 400 days ago), so the story stays true on any day. Lists are split with `;`. `cover_vendor` is a `key` under `vendors`, and `keeper` a `key` under `people`. `category` is any word the place uses.
