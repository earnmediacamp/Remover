import os
import re
import telebot
from telebot.types import Message, Update
from flask import Flask, request

# ─── Config ───────────────────────────────────────────────────────────────
BOT_TOKEN = os.environ.get("TG_LINK_REMOVER_TOKEN", "PASTE_YOUR_BOT_TOKEN_HERE")
# Render automatically injects RENDER_EXTERNAL_URL in the environment
WEBHOOK_URL = os.environ.get("RENDER_EXTERNAL_URL", "URL_NOT_SET") 
DELETE_ORIGINAL = True  # Set False if you don't want original message deleted

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)


# ─── Link Removal ─────────────────────────────────────────────────────────

def remove_links(text: str) -> str:
    """Remove all URLs, HTML links, and Markdown links from text."""
    if not text:
        return text

    text = re.sub(r'<a\s+href=["\'][^"\']*["\'][^>]*>(.*?)</a>', r'\1', text, flags=re.IGNORECASE)
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'https?://\S+', '', text)
    text = re.sub(r'www\.\S+', '', text)
    text = re.sub(r' {2,}', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)

    return text.strip()


# ─── Delete Original Message ──────────────────────────────────────────────

def delete_original(msg: Message):
    if not DELETE_ORIGINAL:
        return
    try:
        bot.delete_message(msg.chat.id, msg.message_id)
    except Exception as e:
        print(f"[delete] Could not delete msg {msg.message_id}: {e}")


# ─── Send Cleaned Message ─────────────────────────────────────────────────

def send_cleaned(msg: Message, text: str, **send_kwargs):
    cleaned = remove_links(text)

    if not cleaned or cleaned.isspace():
        send_kwargs.pop("caption", None)
        if "reply_markup" in send_kwargs:
            del send_kwargs["reply_markup"]
        try:
            bot.send_message(msg.chat.id, "⚠️ Message mein sirf links the, remove karne pe kuch bacha nahi.")
        except Exception:
            pass
        delete_original(msg)
        return

    if "caption" in send_kwargs:
        send_kwargs["caption"] = cleaned
    else:
        send_kwargs["text"] = cleaned

    try:
        bot.send_message(msg.chat.id, cleaned, **{k: v for k, v in send_kwargs.items()
                                                    if k in ("parse_mode", "disable_web_page_preview")})
    except Exception:
        bot.send_message(msg.chat.id, cleaned)

    delete_original(msg)


def handle_media(msg: Message):
    send_kwargs = {}
    reply_markup = msg.reply_markup
    
    if reply_markup and hasattr(reply_markup, "inline_keyboard"):
        cleaned_buttons = []
        for row in reply_markup.inline_keyboard:
            cleaned_row = []
            for btn in row:
                if not btn.url:
                    cleaned_row.append(btn)
            if cleaned_row:
                cleaned_buttons.append(cleaned_row)

        if cleaned_buttons:
            from telebot.types import InlineKeyboardMarkup
            send_kwargs["reply_markup"] = InlineKeyboardMarkup(cleaned_buttons)

    caption = msg.caption or msg.text or ""

    if msg.photo:
        cleaned_caption = remove_links(caption)
        if cleaned_caption:
            bot.send_photo(msg.chat.id, msg.photo[-1].file_id, caption=cleaned_caption, **send_kwargs)
        else:
            bot.send_photo(msg.chat.id, msg.photo[-1].file_id, **send_kwargs)
        delete_original(msg)
        return

    if msg.video:
        cleaned_caption = remove_links(caption)
        if cleaned_caption:
            bot.send_video(msg.chat.id, msg.video.file_id, caption=cleaned_caption, **send_kwargs)
        else:
            bot.send_video(msg.chat.id, msg.video.file_id, **send_kwargs)
        delete_original(msg)
        return

    if msg.animation:
        cleaned_caption = remove_links(caption)
        if cleaned_caption:
            bot.send_animation(msg.chat.id, msg.animation.file_id, caption=cleaned_caption, **send_kwargs)
        else:
            bot.send_animation(msg.chat.id, msg.animation.file_id, **send_kwargs)
        delete_original(msg)
        return

    if msg.document:
        cleaned_caption = remove_links(caption)
        if cleaned_caption:
            bot.send_document(msg.chat.id, msg.document.file_id, caption=cleaned_caption, **send_kwargs)
        else:
            bot.send_document(msg.chat.id, msg.document.file_id, **send_kwargs)
        delete_original(msg)
        return

    if msg.audio:
        cleaned_caption = remove_links(caption)
        if cleaned_caption:
            bot.send_audio(msg.chat.id, msg.audio.file_id, caption=cleaned_caption, **send_kwargs)
        else:
            bot.send_audio(msg.chat.id, msg.audio.file_id, **send_kwargs)
        delete_original(msg)
        return

    if msg.voice:
        cleaned_caption = remove_links(caption)
        if cleaned_caption:
            bot.send_voice(msg.chat.id, msg.voice.file_id, caption=cleaned_caption, **send_kwargs)
        else:
            bot.send_voice(msg.chat.id, msg.voice.file_id, **send_kwargs)
        delete_original(msg)
        return

    if msg.video_note:
        bot.send_video_note(msg.chat.id, msg.video_note.file_id, **send_kwargs)
        delete_original(msg)
        return

    if msg.sticker:
        bot.send_sticker(msg.chat.id, msg.sticker.file_id, **send_kwargs)
        delete_original(msg)
        return


# ─── Message Handlers ─────────────────────────────────────────────────────

@bot.message_handler(commands=["start"])
def cmd_start(msg: Message):
    bot.send_message(
        msg.chat.id,
        "🔗 <b>Link Remover Bot</b>\n\n"
        "Koi bhi message forward karo — text, photo, video, GIF.\n"
        "Links remove karke wapas dunga aur original message delete kar dunga.",
        parse_mode="HTML",
    )

@bot.message_handler(content_types=["text"])
def handle_text(msg: Message):
    cleaned = remove_links(msg.text)
    send_kwargs = {}
    reply_markup = msg.reply_markup
    
    if reply_markup and hasattr(reply_markup, "inline_keyboard"):
        cleaned_buttons = []
        for row in reply_markup.inline_keyboard:
            cleaned_row = [btn for btn in row if not btn.url]
            if cleaned_row:
                cleaned_buttons.append(cleaned_row)
        if cleaned_buttons:
            from telebot.types import InlineKeyboardMarkup
            send_kwargs["reply_markup"] = InlineKeyboardMarkup(cleaned_buttons)

    if cleaned and not cleaned.isspace():
        bot.send_message(msg.chat.id, cleaned, **send_kwargs)
    else:
        bot.send_message(msg.chat.id, "⚠️ Message mein sirf links the, remove karne pe kuch bacha nahi.")

    delete_original(msg)

@bot.message_handler(content_types=["photo", "video", "animation", "document", "audio", "voice", "video_note", "sticker"])
def handle_media_msg(msg: Message):
    handle_media(msg)

@bot.message_handler(func=lambda m: True)
def handle_fallback(msg: Message):
    bot.send_message(msg.chat.id, "⚠️ Ye message type support nahi karta.")


# ─── Flask Webhook Server for Render ──────────────────────────────────────

@app.route('/' + BOT_TOKEN, methods=['POST'])
def getMessage():
    json_string = request.get_data().decode('utf-8')
    update = Update.de_json(json_string)
    bot.process_new_updates([update])
    return "!", 200

@app.route("/")
def webhook():
    return "Bot is running on Render!", 200

if __name__ == "__main__":
    bot.remove_webhook()
    
    # Automatically set webhook using Render's domain
    if WEBHOOK_URL != "URL_NOT_SET":
        bot.set_webhook(url=f"{WEBHOOK_URL}/{BOT_TOKEN}")
        print(f"Webhook set to: {WEBHOOK_URL}/{BOT_TOKEN}")
    else:
        print("Warning: RENDER_EXTERNAL_URL is not set. Webhook may not work.")

    # Render provides PORT environment variable dynamically
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
  
