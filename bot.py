"""Arabic free-games Telegram channel. Data: GamerPower.com. No dependencies."""
import html, json, os, pathlib, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

API = "https://www.gamerpower.com/api/giveaways?sort-by=date"
STATE = pathlib.Path("posted.json")
TYPES = {"Game": ("🎮", "لعبة مجانية"), "DLC": ("🧩", "إضافة مجانية")}
MAX_PER_RUN = 3

def get_offers():
    req = urllib.request.Request(API, headers={"User-Agent": "FreeGamesArabicBot/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.status == 201: return []
        data = json.load(r)
    return [o for o in data if o.get("status") == "Active" and o.get("type") in TYPES]

def end_of(o):
    try: return datetime.strptime(o["end_date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except (ValueError, KeyError): return None

def caption(o, reminder=False):
    icon, label = TYPES[o["type"]]
    end = end_of(o)
    lines = ["⏰ <b>ينتهي قريباً!</b>" if reminder else f"{icon} <b>{label} لفترة محدودة</b>", "",
             f"<b>{html.escape(o['title'])}</b>", "",
             f"🕹 المنصة: {html.escape(o['platforms'])}"]
    if o.get("worth") not in (None, "", "N/A"):
        lines.append(f"💰 السعر الأصلي: <s>{html.escape(o['worth'])}</s> ← مجاناً")
    else:
        lines.append("💰 السعر الأصلي: غير متوفر من المصدر")
    if end:
        local = end + timedelta(hours=3)
        lines.append(f"⏳ ينتهي: {local:%Y/%m/%d - %H:%M} (بتوقيت بغداد)")
    else:
        lines.append("⏳ ينتهي: غير محدد، لحّگ عليه بسرعة")
    lines += ["", "⚠️ قد ينتهي العرض مبكراً أو لا يتوفر في بعض الدول.",
              "المصدر: GamerPower.com", "", "#ألعاب_مجانية"]
    return "\n".join(lines)

def telegram(method, payload):
    req = urllib.request.Request(f"https://api.telegram.org/bot{os.environ['BOT_TOKEN']}/{method}",
        json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def send(o, reminder=False):
    base = {"chat_id": os.environ["CHANNEL_ID"], "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": [[{"text": "🎁 احصل عليها", "url": o["open_giveaway_url"]}]]}}
    text = caption(o, reminder)
    try:
        telegram("sendPhoto", {**base, "photo": o["image"], "caption": text})
    except urllib.error.HTTPError as e:
        if e.code != 400: raise
        telegram("sendMessage", {**base, "text": text})

def run(offers):
    first = not STATE.exists()
    seen = {} if first else json.loads(STATE.read_text())
    save = lambda: STATE.write_text(json.dumps(seen))
    if first:  # don't flood the channel with the whole backlog
        seen.update({str(o["id"]): False for o in offers[MAX_PER_RUN:]})
        save()
    soon = datetime.now(timezone.utc) + timedelta(hours=24)
    new = [(o, False) for o in offers if str(o["id"]) not in seen]
    ending = [(o, True) for o in offers if seen.get(str(o["id"])) is False
              and end_of(o) and soon - timedelta(hours=24) < end_of(o) <= soon]
    for o, reminder in (new[::-1] + ending)[:MAX_PER_RUN]:
        key = str(o["id"]); old = seen.get(key)
        # a new offer already inside its last day needs no second reminder
        seen[key] = reminder or bool(end_of(o) and end_of(o) <= soon); save()
        try:
            send(o, reminder)
        except urllib.error.HTTPError:  # Telegram refused: retry next run
            if old is None: del seen[key]
            else: seen[key] = old
            save(); raise
        time.sleep(3)
    save()

if __name__ == "__main__":
    run(get_offers())
