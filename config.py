"""
config.py
---------
Central configuration for the Telegram Automation Suite.

The bot token is read from a .env file (see .env.example) so that
students never hardcode / commit their real token.
"""

import os
from dotenv import load_dotenv

load_dotenv()  # reads .env in the project root, if present

# Telegram Bot token obtained from @BotFather. Can be left blank here
# and entered directly in the GUI at runtime instead.
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# SQLite database file used to persist subscribers, auto-reply rules
# and broadcast history.
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot_data.db")

# Folder where files sent by the admin (for the "send file" feature)
# are cached/looked up from.
FILES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shared_files")
os.makedirs(FILES_DIR, exist_ok=True)
