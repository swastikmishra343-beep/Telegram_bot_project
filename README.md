# Telegram Automation Suite
**Python Programming Laboratory — Mini Project (Theme: Automation of Everyday Applications)**

A desktop application (Tkinter GUI + Telegram bot) that automates common
Telegram admin tasks: notifications, auto-replies, broadcasting messages,
sending files, and creating polls — all through one control panel.

---

## 1. Features (mapped to assignment requirements)

| Requirement            | Implementation |
|-------------------------|-----------------|
| Sending notifications   | `BotWorker.send_notification()` — pushes a message to a single chat ID |
| Auto replying            | Keyword → response rules stored in SQLite, matched in `handle_message()` |
| Broadcasting messages    | "Broadcast Message" tab sends text to every registered subscriber |
| Sending files             | "Send File" tab pushes any document to every subscriber with an optional caption |
| Poll creation             | "Create Poll" tab builds a question + up to 10 options, anonymous/multi-answer toggles |

Subscribers are captured automatically the first time a user sends
`/start` (or any message) to the bot — no manual chat-ID entry needed.

---

## 2. Architecture

```
┌─────────────────────────┐        SQLite         ┌────────────────────────┐
│   gui_app.py (Tkinter)  │ <───── bot_data.db ───>│   bot_worker.py         │
│   runs on MAIN thread    │                        │   python-telegram-bot   │
│                          │  asyncio.run_coroutine  │   runs on a BACKGROUND │
│  Broadcast / File / Poll │ ───────threadsafe─────> │   thread + its own     │
│  / Auto-reply / Log tabs │                        │   asyncio event loop    │
└─────────────────────────┘                        └───────────┬────────────┘
                                                                  │
                                                          Telegram Bot API
                                                                  │
                                                          ┌───────▼────────┐
                                                          │  Telegram users │
                                                          └────────────────┘
```

* **Tkinter** cannot share an event loop with `python-telegram-bot`'s
  async `Application`, so the bot runs in its own daemon thread with
  its own `asyncio` loop. The GUI schedules bot actions safely with
  `asyncio.run_coroutine_threadsafe(...)`.
* **SQLite** (`database.py`) persists subscribers, auto-reply rules,
  and a log of every broadcast — satisfying the "handle files and
  databases" learning outcome without needing an external DB server.

### File structure
```
telegram_bot_project/
├── main.py            # entry point – launches the GUI
├── gui_app.py          # Tkinter admin control panel
├── bot_worker.py        # Telegram bot logic (background thread)
├── database.py           # SQLite persistence layer
├── config.py              # token / path configuration
├── requirements.txt        # pip dependencies
├── .env.example              # sample environment file for the token
└── README.md
```

---

## 3. Setup instructions

### Step 1 — Create a Telegram bot
1. Open Telegram, search for **@BotFather**.
2. Send `/newbot` and follow the prompts (choose a name and a unique
   username ending in `bot`).
3. BotFather replies with an **API token** — copy it.

### Step 2 — Install dependencies
```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Step 3 — Provide the token
Either:
- Copy `.env.example` to `.env` and paste the token, **or**
- Leave `.env` blank and paste the token directly into the "Bot Token"
  field in the GUI at runtime.

### Step 4 — Run
```bash
python main.py
```
Click **Start Bot** in the GUI. In Telegram, open your bot and send
`/start` to register as a subscriber (do this from 2–3 different
Telegram accounts/devices before the demo so broadcasts have multiple
recipients to show off).

---

## 4. Demo script (for practical examination)

1. Start the app, paste the token, click **Start Bot** — status turns
   to "Bot is running".
2. From a phone, send `/start` to the bot — show the new entry appear
   in the **Subscribers** tab after clicking Refresh.
3. **Auto-Reply Rules** tab: add a rule, e.g. trigger `price`, response
   `Our plans start at ₹499/month.` Then message the bot "what's the
   price?" from a phone and show the automatic reply.
4. **Broadcast Message** tab: type an announcement, click Broadcast —
   show it arriving on the phone.
5. **Send File** tab: browse to a PDF/image, click Broadcast File —
   show it arriving as a document.
6. **Create Poll** tab: enter a question and 2-3 options, click
   Create & Broadcast Poll — show the poll appear in Telegram and vote
   on it live.
7. **Activity Log** tab: show the running log of every action taken.

---

## 5. Notes on extending the project
- Swap SQLite for a hosted DB (PostgreSQL/MySQL) by editing
  `database.py` only — the rest of the app is unaffected.
- Add scheduled/recurring notifications with the `apscheduler` library
  by calling `bot_worker.send_notification()` from a scheduled job.
- Add image broadcasting via `bot.send_photo` alongside
  `broadcast_file()` for a richer media experience.

---

## 6. Group members
- Member 1 — Swastik Mishra / Roll No. : 25108A0021
- Member 2 — Janvi Bondre / Roll No. : 25108A0026
- Member 3 — Moksha Parmar / Roll No. : 25108A0002

## 7. Libraries used
- [`python-telegram-bot`](https://docs.python-telegram-bot.org/) v21 (async, actively maintained)
- `tkinter` (built into Python) for the GUI
- `sqlite3` (built into Python) for persistence
- `python-dotenv` for reading the bot token from `.env`
