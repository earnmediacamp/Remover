import os
import re
import telebot
from telebot.types import Message, Update, BotCommand
from flask import Flask, request

# ─── Config ───────────────────────────────────────────────────────────────
BOT_TOKEN = os.environ.get("TG_LINK_REMOVER_TOKEN", "YOUR_BOT_TOKEN")
WEBHOOK_URL = os.environ.get("RENDER_EXTERNAL_URL", "URL_NOT_SET") 
DELETE_ORIGINAL = True
BASE_DOMAIN = "https://earnrupee.vercel.app"

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

# ─── In-Memory Storage for Links ──────────────────────────────────────────
USER_LINKS = {}

def get_user_links(chat_id):
    if chat_id not in USER_LINKS:
        USER_LINKS[chat_id] = {"main": None, "track": None, "refer": None}
    return USER_LINKS[chat_id]

# ─── Bot Start & Step-by-Step Guide ───────────────────────────────────────

@bot.message_handler(commands=["start"])
def cmd_start(msg: Message):
    bot.send_message(
        msg.chat.id,
        "🔗 <b>Welcome to Smart Link Replacer Bot!</b>\n\n"
        "Yeh bot aapke forwarded messages mein automatically aapke campaign links set kar dega.\n\n"
        "<b>👇 USE KARNE KA STEP-BY-STEP TARIQA:</b>\n\n"
        "<b>Step 1:</b> Menu (≡) button par click karein aur <code>/setid</code> select karein.\n"
        "<b>Step 2:</b> Bot aapse ID mangega, wahan sirf apna naya number (jaise <b>225</b>) type karke bhej dein.\n"
        "<b>Step 3:</b> Ab apna message is bot ko forward kar dein.\n\n"
        "✨ <i>Bas! Bot turant original links ko hata kar aapke naye links wahan fit kar dega.</i>",
        parse_mode="HTML",
    )

# ─── Interactive Campaign ID Setup ────────────────────────────────────────

@bot.message_handler(commands=["setid"])
def ask_campaign_id(msg: Message):
    sent_msg = bot.send_message(
        msg.chat.id, 
        "🔢 <b>Naya Campaign ID bhejein:</b>\n\n"
        "Kripya sirf ID number type karein (Example: <i>225</i>)", 
        parse_mode="HTML"
    )
    bot.register_next_step_handler(sent_msg, process_campaign_id)

def process_campaign_id(msg: Message):
    if not msg.text or msg.text.startswith('/'):
        bot.send_message(msg.chat.id, "⚠️ Action cancel ho gaya. ID set karne ke liye wapas /setid dabayein.")
        return
    
    camp_id = msg.text.strip()
    links = get_user_links(msg.chat.id)
    
    # Links setup: Main & Refer dynamic, Track static
    links["main"] = f"{BASE_DOMAIN}/camp/c/?o={camp_id}"
    links["track"] = f"{BASE_DOMAIN}/tracking"
    links["refer"] = f"{BASE_DOMAIN}/camp/refer/?o={camp_id}"
    
    bot.reply_to(
        msg, 
        f"✅ <b>Success! ID '{camp_id}' ke liye links set ho gaye:</b>\n\n"
        f"🔹 <b>Main:</b> {links['main']}\n"
        f"📊 <b>Track:</b> {links['track']}\n"
        f"🎁 <b>Refer:</b> {links['refer']}\n\n"
        f"👉 <i>Ab aap apna message forward kar sakte hain!</i>", 
        parse_mode="HTML",
        disable_web_page_preview=True
    )

@bot.message_handler(commands=["mylinks"])
def check_links(msg: Message):
    links = get_user_links(msg.chat.id)
    bot.send_message(
        msg.chat.id,
        f"<b>Aapke Current Links (Jo abhi set hain):</b>\n\n"
        f"<b>Main:</b> {links['main'] or 'Not Set ❌'}\n"
        f"<b>Tracking:</b> {links['track'] or 'Not Set ❌'}\n"
        f"<b>Refer:</b> {links['refer'] or 'Not Set ❌'}",
        parse_mode="HTML",
        disable_web_page_preview=True
    )

# ─── Position-Lock Link Replacement Logic ─────────────────────────────────

def replace_links_hybrid(text: str, chat_id: int) -> str:
    if not text:
        return text

    links = get_user_links(chat_id)
    url_count = 0

    text = re.sub(r'<a\s+href=["\']([^"\']*)["\'][^>]*>.*?</a>', r'\1', text, flags=re.IGNORECASE)
    text = re.sub(r'\[.*?\]\((.*?)\)', r'\1', text)

    url_pattern = r'https?://\S+|www\.\S+'

    def replacer(match):
        nonlocal url_count
        url_count += 1
        start_pos = match.start()
        
        context = match.string[max(0, start_pos - 40):start_pos].lower()
        original_url = match.group(0)

        # RULE 1: Pehla link hamesha Main Link hoga (chahe koi bhi keyword ho)
        if url_count == 1:
            return links['main'] if links['main'] else original_url
            
        # RULE 2: Tracking keyword ko pakdo
        elif 'track' in context:
            return links['track'] if links['track'] else original_url
            
        # RULE 3: Refer/Campaign keyword ko pakdo
        elif 'refer' in context or 'campaign' in context:
            return links['refer'] if links['refer'] else original_url
        
        # RULE 4: Sequence Fallback (Agar keyword na mile)
        elif url_count == 2:
            return links['track'] if links['track'] else original_url
        elif url_count == 3:
            return links['refer'] if links['refer'] else original_url
        
        return original_url 

    new_text = re.sub(url_pattern, replacer, text)
    return new_text.strip()

def delete_original(msg: Message):
    if not DELETE_ORIGINAL:
        return
    try:
        bot.delete_message(msg.chat.id, msg.message_id)
    except Exception:
        pass

def process_and_send(msg: Message, original_text: str, is_media: bool = False, **kwargs):
    links = get_user_links(msg.chat.id)
    if not any([links['main'], links['track'], links['refer']]):
        bot.send_message(msg.chat.id, "⚠️ **Pehle apna Campaign ID set karein!**\nMenu ≡ se `/setid` dabayein.", parse_mode="Markdown")
        return

    cleaned_text = replace_links_hybrid(original_text, msg.chat.id)

    reply_markup = msg.reply_markup
    if reply_markup and hasattr(reply_markup, "inline_keyboard"):
        cleaned_buttons = []
        for row in reply_markup.inline_keyboard:
            cleaned_row = [btn for btn in row if not btn.url]
            if cleaned_row:
                cleaned_buttons.append(cleaned_row)
        if cleaned_buttons:
            from telebot.types import InlineKeyboardMarkup
            kwargs["reply_markup"] = InlineKeyboardMarkup(cleaned_buttons)
        elif "reply_markup" in kwargs:
            del kwargs["reply_markup"]

    try:
        if is_media:
            kwargs['caption'] = cleaned_text
            if msg.photo: bot.send_photo(msg.chat.id, msg.photo[-1].file_id, **kwargs)
            elif msg.video: bot.send_video(msg.chat.id, msg.video.file_id, **kwargs)
            elif msg.document: bot.send_document(msg.chat.id, msg.document.file_id, **kwargs)
            elif msg.animation: bot.send_animation(msg.chat.id, msg.animation.file_id, **kwargs)
        else:
            bot.send_message(msg.chat.id, cleaned_text, disable_web_page_preview=True, **kwargs)
        
        delete_original(msg)
    except Exception as e:
        bot.send_message(msg.chat.id, f"⚠️ Error sending message: {e}")

# ─── Handlers ─────────────────────────────────────────────────────────────

@bot.message_handler(content_types=["text"])
def handle_text(msg: Message):
    if msg.text.startswith('/'): 
        return
    process_and_send(msg, msg.text)

@bot.message_handler(content_types=["photo", "video", "document", "animation"])
def handle_media_msg(msg: Message):
    caption = msg.caption or msg.text or ""
    process_and_send(msg, caption, is_media=True)

# ─── Flask Webhook Server & Set Menu Commands ─────────────────────────────

@app.route('/' + BOT_TOKEN, methods=['POST'])
def getMessage():
    json_string = request.get_data().decode('utf-8')
    update = Update.de_json(json_string)
    bot.process_new_updates([update])
    return "!", 200

@app.route("/")
def webhook():
    return "Link Replacer Bot is running on Render!", 200

def setup_bot_menu():
    """Menu button me commands add karne ka function"""
    commands = [
        BotCommand("start", "Guide padhein"),
        BotCommand("setid", "Naya Campaign ID dalein (Interactive)"),
        BotCommand("mylinks", "Apne current set links dekhein")
    ]
    try:
        bot.set_my_commands(commands)
        print("Telegram bot menu commands set successfully!")
    except Exception as e:
        print(f"Failed to set bot commands: {e}")

if __name__ == "__main__":
    setup_bot_menu()
    bot.remove_webhook()
    if WEBHOOK_URL != "URL_NOT_SET":
        bot.set_webhook(url=f"{WEBHOOK_URL}/{BOT_TOKEN}")
        print(f"Webhook set: {WEBHOOK_URL}/{BOT_TOKEN}")
    
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
            
