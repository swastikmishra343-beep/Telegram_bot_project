"""
gui_app.py
----------
Tkinter desktop GUI that acts as the admin control panel for the
Telegram Automation Suite. Lets the operator, without touching code:

    1. Start/stop the bot with a token
    2. Broadcast a text message to every subscriber
    3. Broadcast a file/document to every subscriber
    4. Create and broadcast a poll
    5. Manage keyword -> auto-reply rules
    6. View the list of subscribers and recent broadcast history
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime

import database as db
from bot_worker import BotWorker
from config import BOT_TOKEN


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Telegram Automation Suite")
        self.geometry("820x600")
        self.minsize(760, 560)

        self.bot_worker: BotWorker | None = None

        self._build_layout()
        self.refresh_subscribers()
        self.refresh_autoreplies()

    # ------------------------------------------------------------ layout --
    def _build_layout(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="Bot Token:").pack(side="left")
        self.token_var = tk.StringVar(value=BOT_TOKEN)
        ttk.Entry(top, textvariable=self.token_var, width=45, show="*").pack(
            side="left", padx=5
        )
        self.start_btn = ttk.Button(top, text="Start Bot", command=self.start_bot)
        self.start_btn.pack(side="left", padx=5)
        self.stop_btn = ttk.Button(
            top, text="Stop Bot", command=self.stop_bot, state="disabled"
        )
        self.stop_btn.pack(side="left", padx=5)

        self.status_var = tk.StringVar(value="Bot is not running")
        ttk.Label(top, textvariable=self.status_var, foreground="#b00").pack(
            side="left", padx=15
        )

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.tab_broadcast = ttk.Frame(notebook, padding=10)
        self.tab_file = ttk.Frame(notebook, padding=10)
        self.tab_poll = ttk.Frame(notebook, padding=10)
        self.tab_autoreply = ttk.Frame(notebook, padding=10)
        self.tab_subscribers = ttk.Frame(notebook, padding=10)
        self.tab_log = ttk.Frame(notebook, padding=10)

        notebook.add(self.tab_broadcast, text="Broadcast Message")
        notebook.add(self.tab_file, text="Send File")
        notebook.add(self.tab_poll, text="Create Poll")
        notebook.add(self.tab_autoreply, text="Auto-Reply Rules")
        notebook.add(self.tab_subscribers, text="Subscribers")
        notebook.add(self.tab_log, text="Activity Log")

        self._build_broadcast_tab()
        self._build_file_tab()
        self._build_poll_tab()
        self._build_autoreply_tab()
        self._build_subscribers_tab()
        self._build_log_tab()

    # ----------------------------------------------------- bot lifecycle --
    def start_bot(self):
        token = self.token_var.get().strip()
        if not token:
            messagebox.showerror("Missing token", "Please enter your bot token first.")
            return
        self.bot_worker = BotWorker(
            token, on_status=self.set_status_threadsafe, on_log=self.log_threadsafe
        )
        self.bot_worker.start()
        self.status_var.set("Starting...")
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")

    def stop_bot(self):
        if self.bot_worker:
            self.bot_worker.stop()
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")

    def set_status_threadsafe(self, text):
        self.after(0, lambda: self.status_var.set(text))

    def log_threadsafe(self, text):
        def _append():
            ts = datetime.now().strftime("%H:%M:%S")
            self.log_box.insert("end", f"[{ts}] {text}\n")
            self.log_box.see("end")
        self.after(0, _append)

    def _require_running_bot(self) -> bool:
        if not self.bot_worker or not self.bot_worker.loop or not self.bot_worker.loop.is_running():
            messagebox.showwarning("Bot not running", "Start the bot first.")
            return False
        return True

    # --------------------------------------------------- broadcast tab --
    def _build_broadcast_tab(self):
        f = self.tab_broadcast
        ttk.Label(f, text="Message to broadcast to all subscribers:").pack(anchor="w")
        self.broadcast_text = tk.Text(f, height=10)
        self.broadcast_text.pack(fill="both", expand=True, pady=5)
        ttk.Button(f, text="Broadcast to All Subscribers", command=self.do_broadcast_text).pack(
            anchor="e"
        )

    def do_broadcast_text(self):
        if not self._require_running_bot():
            return
        text = self.broadcast_text.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("Empty message", "Type a message to broadcast.")
            return
        self.bot_worker.run_coro(self.bot_worker.broadcast_text(text))
        self.broadcast_text.delete("1.0", "end")

    # --------------------------------------------------------- file tab --
    def _build_file_tab(self):
        f = self.tab_file
        ttk.Label(f, text="Send a file/document to every subscriber:").pack(anchor="w")

        row = ttk.Frame(f)
        row.pack(fill="x", pady=5)
        self.file_path_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.file_path_var, width=60).pack(side="left", padx=5)
        ttk.Button(row, text="Browse...", command=self.browse_file).pack(side="left")

        ttk.Label(f, text="Caption (optional):").pack(anchor="w", pady=(10, 0))
        self.file_caption_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.file_caption_var, width=60).pack(anchor="w", pady=5)

        ttk.Button(f, text="Broadcast File", command=self.do_broadcast_file).pack(anchor="e", pady=10)

    def browse_file(self):
        path = filedialog.askopenfilename()
        if path:
            self.file_path_var.set(path)

    def do_broadcast_file(self):
        if not self._require_running_bot():
            return
        path = self.file_path_var.get().strip()
        if not path:
            messagebox.showinfo("No file", "Choose a file to send.")
            return
        self.bot_worker.run_coro(
            self.bot_worker.broadcast_file(path, self.file_caption_var.get().strip())
        )

    # --------------------------------------------------------- poll tab --
    def _build_poll_tab(self):
        f = self.tab_poll
        ttk.Label(f, text="Poll question:").pack(anchor="w")
        self.poll_question_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.poll_question_var, width=60).pack(anchor="w", pady=5)

        ttk.Label(f, text="Options (one per line, 2-10 options):").pack(anchor="w", pady=(10, 0))
        self.poll_options_text = tk.Text(f, height=6)
        self.poll_options_text.pack(fill="x", pady=5)

        opts_row = ttk.Frame(f)
        opts_row.pack(fill="x", pady=5)
        self.poll_anonymous_var = tk.BooleanVar(value=True)
        self.poll_multi_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts_row, text="Anonymous", variable=self.poll_anonymous_var).pack(side="left")
        ttk.Checkbutton(opts_row, text="Allow multiple answers", variable=self.poll_multi_var).pack(
            side="left", padx=10
        )

        ttk.Button(f, text="Create & Broadcast Poll", command=self.do_broadcast_poll).pack(
            anchor="e", pady=10
        )

    def do_broadcast_poll(self):
        if not self._require_running_bot():
            return
        question = self.poll_question_var.get().strip()
        options = [
            line.strip()
            for line in self.poll_options_text.get("1.0", "end").splitlines()
            if line.strip()
        ]
        if not question or len(options) < 2:
            messagebox.showinfo("Incomplete poll", "Provide a question and at least 2 options.")
            return
        self.bot_worker.run_coro(
            self.bot_worker.broadcast_poll(
                question, options, self.poll_anonymous_var.get(), self.poll_multi_var.get()
            )
        )

    # ---------------------------------------------------- autoreply tab --
    def _build_autoreply_tab(self):
        f = self.tab_autoreply
        form = ttk.Frame(f)
        form.pack(fill="x")

        ttk.Label(form, text="Trigger keyword:").grid(row=0, column=0, sticky="w")
        self.trigger_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.trigger_var, width=25).grid(row=0, column=1, padx=5)

        ttk.Label(form, text="Response:").grid(row=1, column=0, sticky="w", pady=5)
        self.response_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.response_var, width=50).grid(row=1, column=1, padx=5)

        ttk.Button(form, text="Add Rule", command=self.add_autoreply).grid(row=0, column=2, rowspan=2, padx=10)

        self.autoreply_tree = ttk.Treeview(
            f, columns=("trigger", "response"), show="headings", height=12
        )
        self.autoreply_tree.heading("trigger", text="Trigger")
        self.autoreply_tree.heading("response", text="Response")
        self.autoreply_tree.pack(fill="both", expand=True, pady=10)

        ttk.Button(f, text="Delete Selected Rule", command=self.delete_autoreply).pack(anchor="e")

    def add_autoreply(self):
        trigger = self.trigger_var.get().strip()
        response = self.response_var.get().strip()
        if not trigger or not response:
            messagebox.showinfo("Incomplete rule", "Enter both a trigger and a response.")
            return
        db.add_autoreply(trigger, response)
        self.trigger_var.set("")
        self.response_var.set("")
        self.refresh_autoreplies()

    def delete_autoreply(self):
        sel = self.autoreply_tree.selection()
        if not sel:
            return
        rule_id = int(sel[0])
        db.delete_autoreply(rule_id)
        self.refresh_autoreplies()

    def refresh_autoreplies(self):
        for row in self.autoreply_tree.get_children():
            self.autoreply_tree.delete(row)
        for rule in db.get_autoreplies():
            self.autoreply_tree.insert(
                "", "end", iid=str(rule["id"]), values=(rule["trigger"], rule["response"])
            )

    # -------------------------------------------------- subscribers tab --
    def _build_subscribers_tab(self):
        f = self.tab_subscribers
        top = ttk.Frame(f)
        top.pack(fill="x")
        self.subscriber_count_var = tk.StringVar(value="Subscribers: 0")
        ttk.Label(top, textvariable=self.subscriber_count_var, font=("", 10, "bold")).pack(
            side="left"
        )
        ttk.Button(top, text="Refresh", command=self.refresh_subscribers).pack(side="right")

        self.subscribers_tree = ttk.Treeview(
            f, columns=("chat_id", "username", "first_name", "joined_at"), show="headings", height=16
        )
        for col, label in [
            ("chat_id", "Chat ID"),
            ("username", "Username"),
            ("first_name", "First Name"),
            ("joined_at", "Joined At"),
        ]:
            self.subscribers_tree.heading(col, text=label)
        self.subscribers_tree.pack(fill="both", expand=True, pady=10)

    def refresh_subscribers(self):
        for row in self.subscribers_tree.get_children():
            self.subscribers_tree.delete(row)
        users = db.get_all_users()
        for u in users:
            self.subscribers_tree.insert(
                "", "end", values=(u["chat_id"], u["username"], u["first_name"], u["joined_at"])
            )
        self.subscriber_count_var.set(f"Subscribers: {len(users)}")

    # --------------------------------------------------------- log tab --
    def _build_log_tab(self):
        f = self.tab_log
        self.log_box = tk.Text(f, state="normal")
        self.log_box.pack(fill="both", expand=True)


def launch():
    db.init_db()
    app = App()
    app.mainloop()
