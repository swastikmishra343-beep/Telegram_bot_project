"""
bot_worker.py
-------------
Wraps python-telegram-bot's Application inside a background thread so
it can run alongside a Tkinter GUI (Tkinter needs the main thread's
event loop, python-telegram-bot needs an asyncio event loop).

Exposes the five required automation features as plain methods that
the GUI thread can call safely via asyncio.run_coroutine_threadsafe:

    * send_notification()   -> notify a single user
    * handle auto-reply      -> built into handle_message()
    * broadcast_text()       -> broadcast a message to every subscriber
    * broadcast_file()       -> broadcast a document/photo to everyone
    * broadcast_poll()       -> create + broadcast a poll to everyone
"""

import asyncio
import threading

from telegram import Update, InputFile
from telegram.constants import ParseMode
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

import database as db


class BotWorker(threading.Thread):
    """Runs the Telegram bot's asyncio event loop in its own thread."""

    def __init__(self, token: str, on_status=None, on_log=None):
        super().__init__(daemon=True)
        self.token = token
        self.on_status = on_status or (lambda msg: None)   # GUI status label callback
        self.on_log = on_log or (lambda msg: None)          # GUI activity log callback
        self.loop = None
        self.application = None
        self._ready = threading.Event()

    # -------------------------------------------------- thread lifecycle --
    def run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._start())
            self._ready.set()
            self.loop.run_forever()
        except Exception as exc:  # noqa: BLE001
            self.on_status(f"Error: {exc}")

    def wait_until_ready(self, timeout=15):
        return self._ready.wait(timeout)

    async def _start(self):
        self.application = ApplicationBuilder().token(self.token).build()
        self.application.add_handler(CommandHandler("start", self.cmd_start))
        self.application.add_handler(CommandHandler("help", self.cmd_help))
        self.application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message)
        )
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling(drop_pending_updates=True)
        self.on_status("Bot is running")
        self.on_log("Bot started and polling for updates.")

    def stop(self):
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self._stop(), self.loop)

    async def _stop(self):
        try:
            await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()
        finally:
            self.on_status("Bot stopped")
            self.on_log("Bot stopped.")
            self.loop.call_soon_threadsafe(self.loop.stop)

    # ------------------------------------------------------- handlers --
    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        is_new = db.add_user(user.id, user.username or "", user.first_name or "")
        text = (
            f"Welcome, {user.first_name}! You are now subscribed to this bot's "
            f"notifications and broadcasts.\nSend /help to see what I can do."
        )
        await update.message.reply_text(text)
        if is_new:
            self.on_log(f"New subscriber: {user.first_name} ({user.id})")

    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "This bot supports:\n"
            "• /start – subscribe to notifications\n"
            "• Automatic replies to certain keywords\n"
            "• Broadcast messages, files and polls from the admin\n"
        )

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Make sure whoever is chatting is registered as a subscriber too.
        user = update.effective_user
        db.add_user(user.id, user.username or "", user.first_name or "")

        reply = db.find_autoreply(update.message.text or "")
        if reply:
            await update.message.reply_text(reply)
            self.on_log(f"Auto-replied to {user.first_name}: '{update.message.text}'")

    # --------------------------------------------- admin-facing actions --
    async def send_notification(self, chat_id: int, text: str):
        await self.application.bot.send_message(chat_id=chat_id, text=text)

    async def broadcast_text(self, text: str):
        users = db.get_all_users()
        sent = 0
        for u in users:
            try:
                await self.application.bot.send_message(chat_id=u["chat_id"], text=text)
                sent += 1
            except Exception as exc:  # noqa: BLE001
                self.on_log(f"Failed to message {u['chat_id']}: {exc}")
        db.log_broadcast("text", text, sent)
        self.on_log(f"Broadcast text sent to {sent}/{len(users)} subscribers.")
        return sent

    async def broadcast_file(self, filepath: str, caption: str = ""):
        users = db.get_all_users()
        sent = 0
        for u in users:
            try:
                with open(filepath, "rb") as f:
                    await self.application.bot.send_document(
                        chat_id=u["chat_id"], document=InputFile(f), caption=caption
                    )
                sent += 1
            except Exception as exc:  # noqa: BLE001
                self.on_log(f"Failed to send file to {u['chat_id']}: {exc}")
        db.log_broadcast("file", filepath, sent)
        self.on_log(f"Broadcast file sent to {sent}/{len(users)} subscribers.")
        return sent

    async def broadcast_poll(self, question: str, options: list, anonymous: bool, multi: bool):
        users = db.get_all_users()
        sent = 0
        for u in users:
            try:
                await self.application.bot.send_poll(
                    chat_id=u["chat_id"],
                    question=question,
                    options=options,
                    is_anonymous=anonymous,
                    allows_multiple_answers=multi,
                )
                sent += 1
            except Exception as exc:  # noqa: BLE001
                self.on_log(f"Failed to send poll to {u['chat_id']}: {exc}")
        db.log_broadcast("poll", question, sent)
        self.on_log(f"Poll sent to {sent}/{len(users)} subscribers.")
        return sent

    # ------------------------------------------------- thread-safe call --
    def run_coro(self, coro):
        """Schedule an async admin action from the GUI (main) thread."""
        if not self.loop or not self.loop.is_running():
            raise RuntimeError("Bot is not running.")
        return asyncio.run_coroutine_threadsafe(coro, self.loop)
