import os
import copy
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

# ─── Bot Start & Interactive Menu ─────────────────────────────────────────

@bot.message_handler(commands=["start"])
def cmd_start(msg: Message):
    bot.send_message(
        msg.chat.id,
        "🔗 <b>Welcome to Smart Link Replacer Bot!</b>\n\n"
        "Yeh bot automatically aapke campaign links fit karega aur message ko attractive emojis ke sath design karega.\n\n"
        "<b>👇 USE KARNE KA TARIQA:</b>\n"
        "<b>Step 1:</b> Menu (≡) se <code>/setid</code> select karein.\n"
        "<b>Step 2:</b> Apna naya Campaign ID (e.g. <b>225</b>) bhejein.\n"
        "<b>Step 3:</b> Ab apna message is bot ko forward karein.\n\n"
        "✨ <i>Note: Aapke chhupe hue Hyperlinks (text links) 100% safe rahenge!</i>",
        parse_mode="HTML",
    )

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
        bot.send_message(msg.chat.id, "⚠️ Action cancel ho gaya. Wapas /setid dabayein.")
        return
    
    camp_id = msg.text.strip()
    links = get_user_links(msg.chat.id)
    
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
        f"<b>Aapke Current Links:</b>\n\n"
        f"<b>Main:</b> {links['main'] or 'Not Set ❌'}\n"
        f"<b>Tracking:</b> {links['track'] or 'Not Set ❌'}\n"
        f"<b>Refer:</b> {links['refer'] or 'Not Set ❌'}",
        parse_mode="HTML",
        disable_web_page_preview=True
    )

# ─── Ultimate Logic: Emojis + Links + Entity Protection ───────────────────

def smart_replace_and_beautify(text: str, entities: list, chat_id: int):
    """
    Yeh function UTF-16 offsets use karta hai (Telegram standard) taaki emoji add 
    karne par bhi purane hyperlinks aur bold/italic formatting kabhi break na ho.
    """
    if not text:
        return text, entities
        
    links = get_user_links(chat_id)
    text_utf16 = text.encode('utf-16-le')
    adjusted_entities = copy.deepcopy(entities) if entities else []
    
    modifications = [] # Format: (telegram_offset, telegram_length, new_string)
    
    # 1. URL Replacement Rule (Find raw URLs from entities)
    if entities:
        url_entities = [e for e in entities if e.type == 'url']
        url_count = 0
        for e in url_entities:
            url_count += 1
            tg_offset = e.offset
            tg_length = e.length
            
            # Read context safely using bytes
            start_byte = max(0, (tg_offset - 40) * 2)
            context_bytes = text_utf16[start_byte : tg_offset * 2]
            context = context_bytes.decode('utf-16-le', errors='ignore').lower()
            
            original_url = text_utf16[tg_offset * 2 : (tg_offset + tg_length) * 2].decode('utf-16-le', errors='ignore')
            
            # Position-Locked Logic
            if url_count == 1: new_url = links['main'] if links['main'] else original_url
            elif 'track' in context: new_url = links['track'] if links['track'] else original_url
            elif 'refer' in context or 'campaign' in context: new_url = links['refer'] if links['refer'] else original_url
            elif url_count == 2: new_url = links['track'] if links['track'] else original_url
            elif url_count == 3: new_url = links['refer'] if links['refer'] else original_url
            else: new_url = original_url
                
            if new_url != original_url:
                modifications.append((tg_offset, tg_length, new_url))
                
    # 2. Smart Emoji Injection Rule (Line by Line)
    # Regex line padhega, agar keyword match hua toh line ke start me emoji append karega.
    for match in re.finditer(r'^(.+)$', text, flags=re.MULTILINE):
        line = match.group(1)
        lower_line = line.lower()
        py_start = match.start()
        
        # Calculate exactly where this line starts in Telegram's offset standard
        tg_offset = len(text[:py_start].encode('utf-16-le')) // 2
        
        emoji = ""
        # Check Keywords
        if any(word in lower_line for word in ["cashback", "₹", "earn", "rs", "rupee", "paisa"]):
            emoji = "💸 "
        elif any(word in lower_line for word in ["register", "task", "signup", "app"]):
            emoji = "🚀 "
        elif any(word in lower_line for word in ["refer", "invite", "friends"]):
            emoji = "🎁 "
        elif any(word in lower_line for word in ["track", "journey", "step"]):
            emoji = "📊 "
            
        # Agar emoji fix hua aur us line me pehle se emoji nahi hai
        if emoji and not line.strip().startswith(('💸', '🚀', '🎁', '📊', '🔥', '👉', '✨', '👇')):
            modifications.append((tg_offset, 0, emoji))
            
    # Sort all modifications left-to-right to apply them sequentially
    modifications.sort(key=lambda x: x[0])
    
    # Apply modifications strictly on UTF-16 bytes (100% safe for Telegram formatting)
    shift_tg = 0
    final_utf16 = text_utf16
    
    for tg_offset, tg_length, new_str in modifications:
        actual_start_tg = tg_offset + shift_tg
        byte_start = actual_start_tg * 2
        byte_len = tg_length * 2
        
        new_str_bytes = new_str.encode('utf-16-le')
        new_len_tg = len(new_str_bytes) // 2
        
        # Swap the bytes
        final_utf16 = final_utf16[:byte_start] + new_str_bytes + final_utf16[byte_start + byte_len:]
        diff_tg = new_len_tg - tg_length
        
        # Smartly shift entities (Formatting ko update karega bina tode)
        for ent in adjusted_entities:
            if ent.offset > (tg_offset + tg_length - 1):
                ent.offset += diff_tg
            elif ent.offset <= tg_offset and (ent.offset + ent.length) >= (tg_offset + tg_length):
                ent.length += diff_tg
                
        shift_tg += diff_tg
        
    final_text = final_utf16.decode('utf-16-le', errors='ignore')
    return final_text, adjusted_entities

def delete_original(msg: Message):
    if not DELETE_ORIGINAL: return
    try: bot.delete_message(msg.chat.id, msg.message_id)
    except Exception: pass

def process_and_send(msg: Message, is_media: bool = False, **kwargs):
    links = get_user_links(msg.chat.id)
    if not any([links['main'], links['track'], links['refer']]):
        bot.send_message(msg.chat.id, "⚠️ **Pehle apna Campaign ID set karein!**\nMenu ≡ se `/setid` dabayein.", parse_mode="Markdown")
        return

    original_text = msg.caption if is_media else msg.text
    original_entities = msg.caption_entities if is_media else msg.entities

    # Process Final Text and Protected Formatting
    cleaned_text, new_entities = smart_replace_and_beautify(original_text, original_entities, msg.chat.id)

    # Inline URL button remove logic
    reply_markup = msg.reply_markup
    if reply_markup and hasattr(reply_markup, "inline_keyboard"):
        cleaned_buttons = []
        for row in reply_markup.inline_keyboard:
            cleaned_row = [btn for btn in row if not btn.url]
            if cleaned_row: cleaned_buttons.append(cleaned_row)
        if cleaned_buttons:
            from telebot.types import InlineKeyboardMarkup
            kwargs["reply_markup"] = InlineKeyboardMarkup(cleaned_buttons)
        elif "reply_markup" in kwargs:
            del kwargs["reply_markup"]

    try:
        if is_media:
            if cleaned_text: kwargs['caption'] = cleaned_text
            if new_entities: kwargs['caption_entities'] = new_entities
            
            if msg.photo: bot.send_photo(msg.chat.id, msg.photo[-1].file_id, **kwargs)
            elif msg.video: bot.send_video(msg.chat.id, msg.video.file_id, **kwargs)
            elif msg.document: bot.send_document(msg.chat.id, msg.document.file_id, **kwargs)
            elif msg.animation: bot.send_animation(msg.chat.id, msg.animation.file_id, **kwargs)
        else:
            if new_entities: kwargs['entities'] = new_entities
            bot.send_message(msg.chat.id, cleaned_text or "⚠️ Khali Message", disable_web_page_preview=True, **kwargs)
        
        delete_original(msg)
    except Exception as e:
        bot.send_message(msg.chat.id, f"⚠️ Error sending message: {e}")

# ─── Handlers ─────────────────────────────────────────────────────────────

@bot.message_handler(content_types=["text"])
def handle_text(msg: Message):
    if msg.text.startswith('/'): return
    process_and_send(msg, is_media=False)

@bot.message_handler(content_types=["photo", "video", "document", "animation"])
def handle_media_msg(msg: Message):
    process_and_send(msg, is_media=True)

# ─── Flask Webhook Server & Menu Commands ─────────────────────────────────

@app.route('/' + BOT_TOKEN, methods=['POST'])
def getMessage():
    json_string = request.get_data().decode('utf-8')
    update = Update.de_json(json_string)
    bot.process_new_updates([update])
    return "!", 200

@app.route("/")
def webhook(): return "Bot is running on Render!", 200

def setup_bot_menu():
    commands = [
        BotCommand("start", "Guide padhein"),
        BotCommand("setid", "Naya Campaign ID dalein (Interactive)"),
        BotCommand("mylinks", "Apne current set links dekhein")
    ]
    try: bot.set_my_commands(commands)
    except Exception: pass

if __name__ == "__main__":
    setup_bot_menu()
    bot.remove_webhook()
    if WEBHOOK_URL != "URL_NOT_SET":
        bot.set_webhook(url=f"{WEBHOOK_URL}/{BOT_TOKEN}")
        print(f"Webhook set: {WEBHOOK_URL}/{BOT_TOKEN}")
    
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
    
