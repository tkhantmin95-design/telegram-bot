import os
import json
import random
import asyncio
from dotenv import load_dotenv

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from anthropic import AsyncAnthropic

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ANTHROPIC_KEY = os.getenv("ANTHROPIC_API_KEY")

if not TELEGRAM_TOKEN:
    raise SystemExit("Missing TELEGRAM_BOT_TOKEN in .env")
if not ANTHROPIC_KEY:
    raise SystemExit("Missing ANTHROPIC_API_KEY in .env")

# ========== Local movie line storage ==========
MOVIE_DATA_FILE = "movie_lines.json"


def load_movie_data():
    if not os.path.exists(MOVIE_DATA_FILE):
        return {
            "inception": [
                "You mustn't be afraid to dream a little bigger, darling.",
                "What is the most resilient parasite? An idea.",
                "I need to become the idea itself.",
            ],
            "pulp_fiction": [
                "The path of the righteous man is beset on all sides.",
                "I don't need you to tell me how good my coffee is.",
                "Zed's dead, baby. Zed's dead.",
            ],
            "the_matrix": [
                "There is no spoon.",
                "I know kung fu.",
                "Welcome to the real world.",
            ],
        }
    with open(MOVIE_DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


MOVIE_LINES = load_movie_data()
CURRENT_MOVIE = "inception"

# ========== Claude client ==========
claude = AsyncAnthropic(api_key=ANTHROPIC_KEY)


async def generate_human_reply(user_message: str, movie_key: str) -> str:
    lines = MOVIE_LINES.get(movie_key, [])
    sample_lines = random.sample(lines, min(3, len(lines))) if lines else []

    system_prompt = (
        "You are imitating a movie character in chat. Reply in 1-2 short sentences, "
        "colloquial, like a real chat message. No explanations, no formatting. "
        f"Match the vibe of these lines: {sample_lines}"
    )

    try:
        msg = await claude.messages.create(
            model="claude-3-5-sonnet-latest",
            max_tokens=120,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        )
        return msg.content[0].text.strip()
    except Exception as e:
        print("Claude error:", e)
        pool = MOVIE_LINES.get(movie_key, [])
        return random.choice(pool) if pool else "..."


# ========== Human-like send: typing + random delay ==========
async def human_like_send(update: Update, text: str):
    chat_id = update.effective_chat.id
    bot = update.get_bot()
    await bot.send_chat_action(chat_id=chat_id, action="typing")
    await asyncio.sleep(random.uniform(1.5, 4.0))
    await bot.send_message(chat_id=chat_id, text=text)


# ========== Commands ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎬 Movie persona bot is running.\n"
        "Send any message and I'll reply in character.\n"
        "Commands: /movie | /quote | /list | /help"
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Usage:\n"
        "• Any message → Claude reply in movie style\n"
        "• /movie <name> → switch theme (inception / pulp_fiction / the_matrix)\n"
        "• /quote → random line from current movie\n"
        "• /list → list available themes"
    )


async def list_movies(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keys = ", ".join(MOVIE_LINES.keys())
    await update.message.reply_text(f"Themes: {keys}\nCurrent: {CURRENT_MOVIE}")


async def switch_movie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global CURRENT_MOVIE
    args = context.args
    if not args:
        await update.message.reply_text("Usage: /movie <theme>")
        return

    key = args[0].lower()
    if key not in MOVIE_LINES:
        await update.message.reply_text(
            f"Unknown theme. Available: {', '.join(MOVIE_LINES.keys())}"
        )
        return

    CURRENT_MOVIE = key
    await update.message.reply_text(f"✅ Switched to: {key}")


async def random_quote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lines = MOVIE_LINES.get(CURRENT_MOVIE, [])
    if not lines:
        await update.message.reply_text("No lines for this theme.")
        return
    await human_like_send(update, f"🎬 {random.choice(lines)}")


# ========== Message handler ==========
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    if not user_text:
        return

    lower = user_text.lower()

    # Easter eggs
    if any(k in lower for k in ["urgent", "emergency", "急", "紧急"]):
        await human_like_send(update, "⚠️ Urgent signal received. Please try again later.")
        return

    if "who are you" in lower or "你是谁" in lower:
        await human_like_send(update, f"I'm just a voice stuck inside {CURRENT_MOVIE}.")
        return

    reply = await generate_human_reply(user_text, CURRENT_MOVIE)
    await human_like_send(update, reply)


# ========== Startup ==========
def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("movie", switch_movie))
    app.add_handler(CommandHandler("quote", random_quote))
    app.add_handler(CommandHandler("list", list_movies))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("Bot starting...")
    app.run_polling()


if __name__ == "__main__":
    main()