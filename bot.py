#!/usr/bin/env python3
"""
Raja Game Predictor Bot — Telegram
----------------------------------
Entertainment-only "prediction" bot for color/number style games.
⚠️ Disclaimer: This does NOT guarantee winnings. Use for fun.
"""
import os
import json
import random
import asyncio
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application, ApplicationBuilder, CommandHandler, ContextTypes,
    MessageHandler, filters, JobQueue
)

# ---------- Configuration via environment variables ----------
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0") or "0")  # numeric Telegram user id
DEFAULT_INTERVAL_SEC = int(os.getenv("DEFAULT_INTERVAL_SEC", "60"))
SUBSCRIBERS_FILE = os.getenv("SUBSCRIBERS_FILE", "subscribers.json")

if not BOT_TOKEN:
    raise SystemExit("Missing BOT_TOKEN in environment. Create .env from .env.example and set it.")

# ---------- Simple local persistence ----------
def load_subscribers() -> Dict[str, Any]:
    if not os.path.exists(SUBSCRIBERS_FILE):
        return {"chats": [], "interval_sec": DEFAULT_INTERVAL_SEC}
    try:
        with open(SUBSCRIBERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "chats" not in data:
                data["chats"] = []
            if "interval_sec" not in data:
                data["interval_sec"] = DEFAULT_INTERVAL_SEC
            return data
    except Exception:
        return {"chats": [], "interval_sec": DEFAULT_INTERVAL_SEC}

def save_subscribers(data: Dict[str, Any]) -> None:
    tmp = SUBSCRIBERS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, SUBSCRIBERS_FILE)

STATE = load_subscribers()

# ---------- Prediction logic (entertainment only) ----------
COLORS = ["RED", "GREEN", "VIOLET"]
NUMBERS = list(range(0, 10))

def generate_prediction(seed_hint: Optional[str] = None) -> Dict[str, Any]:
    """
    Generates a pseudo "prediction" with light weighting to avoid boring repeats.
    This is NOT based on any real game feed. Entertainment only.
    """
    now = datetime.now(timezone.utc)
    if seed_hint:
        random.seed(f"{seed_hint}-{now.minute}-{now.hour}-{now.day}")
    else:
        random.seed(now.timestamp())

    # Slight weighting trick to vary colors (no real edge!)
    weights = [0.34, 0.34, 0.32]
    color = random.choices(COLORS, weights=weights, k=1)[0]
    number = random.choice(NUMBERS)

    # "Confidence" is decorative
    confidence = random.randint(53, 67)

    # Small "backup" suggestion (hedge) for fun
    backup_color = random.choice([c for c in COLORS if c != color])
    backup_number = random.choice([n for n in NUMBERS if n != number])

    return {
        "ts": now.isoformat(),
        "period_hint": now.strftime("%Y-%m-%d %H:%M UTC"),
        "color": color,
        "number": number,
        "confidence_pct": confidence,
        "backup_color": backup_color,
        "backup_number": backup_number,
    }

def format_prediction(p: Dict[str, Any]) -> str:
    return (
        "<b>Raja Game — Entertainment Prediction</b>\n"
        f"🕒 Period: <code>{p['period_hint']}</code>\n"
        f"🎯 Color: <b>{p['color']}</b>\n"
        f"🔢 Number: <b>{p['number']}</b>\n"
        f"📈 Confidence: <b>{p['confidence_pct']}%</b>\n"
        f"↪️ Backup: <b>{p['backup_color']}</b> / <b>{p['backup_number']}</b>\n"
        "\n"
        "⚠️ <i>Entertainment only — no guarantees. Play responsibly.</i>"
    )

# ---------- Command handlers ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "नमस्ते! 👋\n"
        "This bot posts <b>entertainment-only</b> predictions for Raja-style color/number games.\n\n"
        "Commands:\n"
        "/predict — get a fresh prediction\n"
        "/subscribe — get automatic predictions here\n"
        "/unsubscribe — stop automatic predictions\n"
        "/interval &lt;seconds&gt; — show/set posting interval (admin sets)\n"
        "/help — help & disclaimer\n"
        "\n"
        "⚠️ Responsible Use: This provides no real edge or guarantee. For fun only."
    )
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "<b>How it works</b>\n"
        "• Generates decorative signals (color + number + confidence).\n"
        "• You can /subscribe in a group/channel/private chat to receive auto-posts.\n"
        "• Default interval is {sec}s. Admin can change it.\n"
        "\n"
        "⚠️ <b>Disclaimer</b>: No guarantees. May be illegal in your area. Play responsibly."
    ).format(sec=STATE.get("interval_sec", DEFAULT_INTERVAL_SEC))
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)

async def predict(update: Update, context: ContextTypes.DEFAULT_TYPE):
    p = generate_prediction()
    await update.effective_message.reply_text(format_prediction(p), parse_mode=ParseMode.HTML)

async def subscribe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    chats: List[int] = STATE.get("chats", [])
    if chat_id not in chats:
        chats.append(chat_id)
        STATE["chats"] = chats
        save_subscribers(STATE)
        await update.effective_message.reply_text("✅ Subscribed for automatic predictions here.")
    else:
        await update.effective_message.reply_text("You're already subscribed here. ✅")

async def unsubscribe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    chats: List[int] = STATE.get("chats", [])
    if chat_id in chats:
        chats.remove(chat_id)
        STATE["chats"] = chats
        save_subscribers(STATE)
        await update.effective_message.reply_text("🛑 Unsubscribed from automatic predictions here.")
    else:
        await update.effective_message.reply_text("This chat isn't subscribed.")

def is_admin(user_id: int) -> bool:
    return ADMIN_USER_ID and user_id == ADMIN_USER_ID

async def interval(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id if update.effective_user else 0
    if context.args:
        # attempt to set (admin only)
        if not is_admin(user_id):
            await update.effective_message.reply_text("Only the admin can set the interval.")
            return
        try:
            sec = int(context.args[0])
            if sec < 15:
                await update.effective_message.reply_text("Please keep interval ≥ 15 seconds.")
                return
            STATE["interval_sec"] = sec
            save_subscribers(STATE)
            # reschedule job
            await schedule_broadcast_job(context.application.job_queue, replace=True)
            await update.effective_message.reply_text(f"⏱️ Interval set to {sec} seconds.")
        except ValueError:
            await update.effective_message.reply_text("Usage: /interval <seconds>")
    else:
        await update.effective_message.reply_text(
            f"Current interval: {STATE.get('interval_sec', DEFAULT_INTERVAL_SEC)} seconds.\n"
            "Admin can change it: /interval <seconds>"
        )

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Admin-only manual broadcast
    user_id = update.effective_user.id if update.effective_user else 0
    if not is_admin(user_id):
        await update.effective_message.reply_text("Admin only.")
        return
    msg = " ".join(context.args).strip()
    if not msg:
        await update.effective_message.reply_text("Usage: /broadcast <message>")
        return
    await do_broadcast(context, custom_text=msg)
    await update.effective_message.reply_text("✅ Broadcast sent.")

# ---------- Scheduled job ----------
async def scheduled_prediction(context: ContextTypes.DEFAULT_TYPE):
    await do_broadcast(context)

async def do_broadcast(context: ContextTypes.DEFAULT_TYPE, custom_text: Optional[str] = None):
    chats: List[int] = STATE.get("chats", [])
    if not chats:
        return
    if custom_text is None:
        p = generate_prediction()
        text = format_prediction(p)
    else:
        text = custom_text

    for chat_id in list(chats):
        try:
            await context.bot.send_message(chat_id=chat_id, text=text, parse_mode=ParseMode.HTML, disable_web_page_preview=True)
        except Exception as e:
            # If bot is removed from group/channel, drop it from subscribers
            if "Forbidden" in str(e) or "chat not found" in str(e).lower():
                try:
                    chats.remove(chat_id)
                    STATE["chats"] = chats
                    save_subscribers(STATE)
                except Exception:
                    pass

async def schedule_broadcast_job(job_queue: JobQueue, replace: bool = False):
    # Remove existing job
    if replace:
        for j in job_queue.get_jobs_by_name("auto_broadcast"):
            j.schedule_removal()

    interval_sec = STATE.get("interval_sec", DEFAULT_INTERVAL_SEC)
    job_queue.run_repeating(scheduled_prediction, interval=interval_sec, first=interval_sec, name="auto_broadcast")

# ---------- Main ----------
def main():
    application: Application = ApplicationBuilder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_cmd))
    application.add_handler(CommandHandler("predict", predict))
    application.add_handler(CommandHandler("subscribe", subscribe))
    application.add_handler(CommandHandler("unsubscribe", unsubscribe))
    application.add_handler(CommandHandler("interval", interval))
    application.add_handler(CommandHandler("broadcast", broadcast))

    # schedule job
    application.job_queue.run_once(lambda c: schedule_broadcast_job(application.job_queue), when=1)

    print("Bot is running...")
    application.run_polling(close_loop=False)

if __name__ == "__main__":
    main()
