import base64
import json
import logging
import re
from datetime import datetime, timedelta, timezone

import httpx

from app.config import settings
from app.constants import CATEGORIES, UNITS
from . import keywords as kw
from . import chat_i18n as I
from .chat_i18n import L

log = logging.getLogger("qaldyq.ai")

SYSTEM = f"""You analyze photos of surplus food for a food-rescue platform in Kazakhstan.
Return ONLY one JSON object (no markdown) with these keys:
- product_name: short product name in Kazakh
- category: one of {list(CATEGORIES.keys())}
- estimated_quantity: number (rough estimate of visible amount)
- unit: one of {list(UNITS.keys())}
- description: 1-2 sentences in Kazakh describing ONLY what is visible
- recipient_types: array with values from ["charity", "buyer"] — who is the best fit
- looks_unsafe: true if you see visible spoilage, mold, leaking or damaged packaging, otherwise false
- safety_note: short Kazakh note if looks_unsafe, otherwise empty string
Rules: NEVER guess or state expiry dates. NEVER say the food is safe to eat. If the image is not food, use category "other" and looks_unsafe=false."""


def _clean(raw: dict, demo: bool = False) -> dict:
    cat = raw.get("category") if raw.get("category") in CATEGORIES else "other"
    unit = raw.get("unit") if raw.get("unit") in UNITS else "pcs"
    try:
        qty = float(raw.get("estimated_quantity") or 1)
    except (TypeError, ValueError):
        qty = 1.0
    rec = [r for r in (raw.get("recipient_types") or []) if r in ("charity", "buyer")] or ["charity", "buyer"]
    return {
        "product_name": str(raw.get("product_name") or "Өнім")[:200],
        "category": cat,
        "estimated_quantity": max(qty, 0.1),
        "unit": unit,
        "description": str(raw.get("description") or "")[:600],
        "recipient_types": rec,
        "looks_unsafe": bool(raw.get("looks_unsafe", False)),
        "safety_note": str(raw.get("safety_note") or "")[:300],
        "demo": demo,
    }


def _demo(filename: str) -> dict:
    n = (filename or "").lower()
    table = [
        (("bread", "nan", "нан", "bake", "pastry", "bun", "croissant"),
         ("Нан және тоқаш", "bakery", 12, "pcs", "Жаңа піскен нан-тоқаш өнімдері.")),
        (("veg", "tomato", "potato", "carrot", "apple", "fruit", "көкөніс"),
         ("Көкөніс пен жеміс", "fruits_veg", 5, "kg", "Көкөніс-жеміс партиясы.")),
        (("milk", "dairy", "yogurt", "cheese", "сүт"),
         ("Сүт өнімдері", "dairy", 10, "pcs", "Қаптамадағы сүт өнімдері.")),
    ]
    for keys, (name, cat, qty, unit, desc) in table:
        if any(k in n for k in keys):
            return _clean({"product_name": name, "category": cat, "estimated_quantity": qty,
                           "unit": unit, "description": desc}, demo=True)
    return _clean({"product_name": "Нан және тоқаш", "category": "bakery", "estimated_quantity": 10,
                   "unit": "pcs", "description": "Демо режим: ANTHROPIC_API_KEY бапталмаған, нәтиже мысал ретінде берілді."},
                  demo=True)


HEADERS = lambda: {"x-api-key": settings.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01",  # noqa: E731
                   "content-type": "application/json"}


async def _ask(system: str, messages: list[dict], max_tokens: int = 800) -> str:
    """Anthropic Messages API шақыру, мәтін жауабын қайтарады. Қате болса — exception."""
    body = {"model": settings.ANTHROPIC_MODEL, "max_tokens": max_tokens, "system": system, "messages": messages}
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post("https://api.anthropic.com/v1/messages", headers=HEADERS(), json=body)
        r.raise_for_status()
    return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text").strip()


async def analyze_image(data: bytes, media_type: str, filename: str) -> dict:
    if not settings.ANTHROPIC_API_KEY:
        return _demo(filename)
    body = {
        "model": settings.ANTHROPIC_MODEL,
        "max_tokens": 700,
        "system": SYSTEM,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                              "data": base64.b64encode(data).decode()}},
                {"type": "text", "text": "Analyze this photo and return the JSON."},
            ],
        }],
    }
    headers = {"x-api-key": settings.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01",
               "content-type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.post("https://api.anthropic.com/v1/messages", headers=headers, json=body)
            r.raise_for_status()
        text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
        start, end = text.find("{"), text.rfind("}")
        return _clean(json.loads(text[start:end + 1]))
    except Exception as e:  # noqa: BLE001
        log.warning("AI analyze failed: %s", e)
        res = _demo(filename)
        res["description"] = "AI қолжетімсіз, мәліметтерді қолмен толтырыңыз."
        return res



# ====================== Мәтіннен ұсыныс толтыру ======================
KZ_TZ = timezone(timedelta(hours=5))

PARSE_SYSTEM = f"""You turn a short free-text note from a shop/cafe in Kazakhstan about surplus food into a JSON draft.
Return ONLY one JSON object with keys:
- title: short product name in Kazakh
- category: one of {list(CATEGORIES.keys())}
- quantity: number
- unit: one of {list(UNITS.keys())}
- price: number in tenge (0 if free)
- old_price: original price in tenge if mentioned, else null
- pickup_until_hhmm: "HH:MM" if a pickup deadline time is mentioned, else null
- description: 1 sentence in Kazakh
Rules: NEVER invent an expiry date or say the food is safe. Use only what the text says; guess quantity=1, unit="pcs" if missing."""

CAT_WORDS = {
    "bakery": ["нан", "тоқаш", "бәліш", "самса", "круассан", "булка", "хлеб", "лепёш", "лепеш", "торт", "печень", "пирож", "бауырсақ", "baton", "bread"],
    "fruits_veg": ["алма", "банан", "қияр", "қызанақ", "картоп", "сәбіз", "пияз", "көкөніс", "жеміс", "помидор", "огур", "яблок", "овощ", "фрукт", "капуст", "салат жапырақ"],
    "dairy": ["сүт", "айран", "қатық", "ірімшік", "кефир", "йогурт", "сыр", "творог", "сметан", "молок", "қаймақ", "құрт"],
    "ready_meals": ["палау", "плов", "сорпа", "суп", "салат", "лағман", "манты", "бешбармақ", "сэндвич", "порция", "тамақ", "обед", "ланч", "котлет"],
    "dry_goods": ["күріш", "гречка", "жарма", "макарон", "ұн", "мука", "рис", "крупа", "печенье"],
    "drinks": ["шырын", "сок", "су ", "вода", "компот", "морс", "лимонад", "кофе", "шай"],
}
UNIT_WORDS = [("kg", r"кг|килограмм|kg"), ("l", r"л\b|литр|l\b"), ("portion", r"порц"), ("pcs", r"дана|шт|штук|pcs|қорап|қап")]


def _parse_demo(text: str) -> dict:
    t = text.lower()
    cat = next((c for c, ws in CAT_WORDS.items() if any(w in t for w in ws)), "other")
    qty, unit = 1.0, "pcs"
    for u, pat in UNIT_WORDS:
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:" + pat + ")", t)
        if m:
            qty, unit = float(m.group(1).replace(",", ".")), u
            break
    else:
        m = re.search(r"\b(\d+(?:[.,]\d+)?)\b(?!\s*(?:₸|тг|тенге|теңге|:))", t)
        if m:
            qty = float(m.group(1).replace(",", "."))
    prices = [float(x) for x in re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:₸|тг|тенге|теңге|tg)", t)]
    free = any(w in t for w in ("тегін", "бесплат", "free"))
    price = 0.0 if free or not prices else min(prices)
    old = max(prices) if len(prices) >= 2 and max(prices) > price else None
    hhmm = None
    m = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b", t)
    if m:
        hhmm = f"{int(m.group(1)):02d}:{m.group(2)}"
    # атауы: сандар, бағалар, уақыт және қызмет сөздерін алып тастағаннан кейінгі алғашқы сөздер
    rest = re.sub(r"\d+(?:[.,:]\d+)?\s*(?:₸|тг|тенге|теңге|tg|кг|л\b|литр|порц\w*|дана|шт\w*|pcs)?", " ", text)
    rest = re.sub(r"(?i)\b(тегін|бесплатно|дейін|до|орнына|вместо|бағасы|цена|по|за)\b", " ", rest)
    words = [w for w in re.split(r"[\s,;.!—-]+", rest) if len(w) > 1]
    title = " ".join(words[:4]) or "Өнім"
    return {"title": title[:200].capitalize(), "category": cat, "quantity": qty, "unit": unit,
            "price": price, "old_price": old, "pickup_until_hhmm": hhmm, "description": ""}


def _parse_clean(raw: dict, demo: bool) -> dict:
    try:
        qty = max(float(raw.get("quantity") or 1), 0.1)
    except (TypeError, ValueError):
        qty = 1.0
    try:
        price = max(float(raw.get("price") or 0), 0)
    except (TypeError, ValueError):
        price = 0.0
    try:
        old = float(raw["old_price"]) if raw.get("old_price") not in (None, "") else None
    except (TypeError, ValueError):
        old = None
    hhmm = raw.get("pickup_until_hhmm")
    pickup_until = None
    if isinstance(hhmm, str) and re.fullmatch(r"\d{1,2}:\d{2}", hhmm):
        h, mi = map(int, hhmm.split(":"))
        if h < 24 and mi < 60:
            now = datetime.now(KZ_TZ)
            dt = now.replace(hour=h, minute=mi, second=0, microsecond=0)
            if dt <= now:
                dt += timedelta(days=1)
            pickup_until = dt.isoformat()
    return {
        "title": str(raw.get("title") or "Өнім")[:200],
        "category": raw.get("category") if raw.get("category") in CATEGORIES else "other",
        "quantity": qty,
        "unit": raw.get("unit") if raw.get("unit") in UNITS else "pcs",
        "price": price,
        "old_price": old if old and old > price else None,
        "pickup_until": pickup_until,
        "description": str(raw.get("description") or "")[:600],
        "demo": demo,
    }


async def parse_offer_text(text: str) -> dict:
    if settings.ANTHROPIC_API_KEY:
        try:
            out = await _ask(PARSE_SYSTEM, [{"role": "user", "content": text}], 500)
            return _parse_clean(json.loads(out[out.find("{"):out.rfind("}") + 1]), demo=False)
        except Exception as e:  # noqa: BLE001
            log.warning("AI parse failed: %s", e)
    return _parse_clean(_parse_demo(text), demo=True)


# ====================== Чат-көмекші ======================
CHAT_SYSTEM = """Сен — «Qaldyq Zero» платформасының AI көмекшісісің. Платформа Астанадағы дүкен, кафе, наубайхана
және фермерлердің сатылмай қалған жарамды өнімдерін жеңілдікпен немесе тегін сатып алушылар мен
қайырымдылық ұйымдарына береді. Тамақ қалдықтарын азайту — басты мақсат.

Сайт бойынша білетінің:
- Тіркелу: «Тіркелу» батырмасы → рөл таңдау (сатып алушы, қайырымдылық ұйымы, дүкен/кафе/наубайхана/фермер) → аудан мен мекенжай.
- Сатып алушы/қор: «Өнімдер» бөлімінде іздеу және сүзгілер (санат, дүкен, баға, тек тегін, қашықтық, сұрыптау) бар; «Брондау» басады →
  «Брондарым» бөлімінде дүкен мекенжайы мен телефоны шығады → көрсетілген уақытта барып алады. Бронды бас тартуға болады.
- Төлем сайтта емес, өнімді алған кезде дүкенде тікелей жасалады. Жеткізу жоқ — өзі барып алады.
- «Дүкендер» бөлімінде барлық дүкендер мекенжайымен, қашықтығымен және өнім санымен.
- Дүкен/кафе: «Жаңа ұсыныс» → сурет жүктесе немесе бір сөйлеммен жазса, AI форманы толтырады; жарамдылық мерзімі мен сақтау шарттарын өзі енгізіп,
  қауіпсіздікті растайды. «Ұсыныстарым» → бронь келгенде «Берілді» деп растайды.
- Шикі ет пен балық жариялауға тыйым салынған. Мерзімі өткен ұсыныстар автоматты жасырылады.

Ережелер:
- Пайдаланушы жазған тілде жауап бер (қазақша, орысша немесе ағылшынша), түсінікті әрі достық.
- Кез келген сұраққа жауап бере аласың: сайт, өнімдер, тамақ, рецепт, үнемдеу, экология, жалпы сұрақтар.
  Өнім немесе сайт туралы болса — төмендегі мәліметке сүйен.
- Пайдаланушы өнім атын жазса (мысалы «нан», «сүт», «хлеб»), тізімнен сол өнімге және ұқсас өнімдерге сәйкес келетіндерін тап.
- Өнімдер туралы тек төмендегі «ҚАЗІРГІ ҰСЫНЫСТАР» тізіміне сүйен. Тізімде жоқ өнімді ойлап таппа.
- Өнімді атағанда міндетті түрде оның нөмірін #12 түрінде жаз (сайт оны карточка етіп көрсетеді). Ең көбі 5 өнім ата.
- Мекенжайды мәтінмен айт, координата жазба. Эмодзи қолданба.
- Өнімнің қауіпсіз екенін ешқашан кепілдеме; алған кезде жарамдылық мерзімін тексеруді ескерт."""


def _fmt_offer(o: dict) -> str:
    price = "тегін" if o["price"] == 0 else f'{o["price"]:g} ₸' + (f' (бұрын {o["old_price"]:g} ₸)' if o.get("old_price") else "")
    dist = f', {o["distance_km"]} км' if o.get("distance_km") is not None else ""
    return (f'#{o["id"]} {o["title"]} — {o["quantity"]:g} {UNITS.get(o["unit"], o["unit"])}, {price}; '
            f'{CATEGORIES.get(o["category"], o["category"])}; {o["donor_name"]}, {o.get("donor_address") or ""}{dist}; '
            f'алу {o["pickup_until_local"]} дейін')


async def chat(messages: list[dict], offers: list[dict], user_info: str, lang: str = "kk") -> dict:
    """Жауап: {"reply", "demo", "offer_ids"}. Кілт сөздер бойынша табылған өнімдер әрқашан қосылады."""
    I.LANG.set(lang if lang in ("kk", "ru", "en") else "kk")
    question = messages[-1]["content"]
    matched = [o["id"] for o in _match_products(question, offers)[0]][:5]
    ctx = "\n".join(_fmt_offer(o) for o in offers) or "(қазір қолжетімді ұсыныс жоқ)"
    system = (f"{CHAT_SYSTEM}\n\nСАЙТ ТІЛІ: пайдаланушы сайтты {I.LANG_NAME[I.lang()]} тілінде қолданып отыр — "
              f"сұрақ қай тілде жазылса, сол тілде жауап бер; күмәнді болса {I.LANG_NAME[I.lang()]} тілінде жауап бер."
              f"\n\nПАЙДАЛАНУШЫ: {user_info}\n\nҚАЗІРГІ ҰСЫНЫСТАР (жақыннан алысқа):\n{ctx}")
    if settings.ANTHROPIC_API_KEY:
        try:
            return {"reply": await _ask(system, messages, 1500), "demo": False, "offer_ids": matched}
        except Exception as e:  # noqa: BLE001
            log.warning("AI chat failed: %s", e)
    reply, ids = _chat_demo(question, offers)
    return {"reply": reply, "demo": True, "offer_ids": ids}


# ---------------------- Демо режим: ережелер мен кілт сөздер ----------------------
def _price(o: dict) -> str:
    return L("free") if o["price"] == 0 else f'{o["price"]:g} ₸'


def _line(o: dict) -> str:
    old = f' ({L("was")} {o["old_price"]:g} ₸)' if o.get("old_price") and o["price"] else ""
    dist = f', {o["distance_km"]:.1f} {L("km")}' if o.get("distance_km") is not None else ""
    return f'• #{o["id"]} {I.title(o["title"])} — {_price(o)}{old}; {I.store(o["donor_name"])}, {I.address(o.get("donor_address"))}{dist}'


def _short_store(name: str) -> list[str]:
    """«Береке Маркет» дүкені → ['береке', 'маркет'] — дүкен атауындағы маңызды сөздер."""
    inner = re.findall(r"«([^»]+)»", name) or [name]
    return [w.lower() for w in re.findall(r"\w{4,}", inner[0])]


def _max_price(t: str) -> float | None:
    if not re.search(r"дейін|до |арзан|дешевл|кем|төмен|аспайтын|астам емес|under|below|less than|max|макс|бюджет|шейін", t):
        return None
    nums = [float(x) for x in re.findall(r"(\d{2,6})", t) if float(x) >= 30]
    return min(nums) if nums else None


def _match_products(q: str, offers: list[dict]) -> tuple[list[dict], dict]:
    """Сұраққа сәйкес өнімдер және анықталған сүзгілер."""
    t = kw.norm(q)
    has = lambda *ws: any(kw.has_word(w, t) for w in ws)  # noqa: E731
    f = {
        "free": has("тегін", "тегин", "бесплат", "даром", "free", "ақысыз", "акысыз", "for free"),
        "cheap": has("арзан", "дешев", "недорог", "cheap", "бюджет", "үнемд", "cheapest", "inexpensive"),
        "discount": has("жеңілдік", "женилдик", "скидк", "акци", "sale", "дисконт", "discount", "deal") or "%" in t,
        "near": has("жақын", "жакын", "рядом", "близк", "ближайш", "поблизост", "near", "nearby", "nearest", "қасым", "маңай"),
        "urgent": has("тез", "срочн", "шұғыл", "бүгін", "бугин", "сегодня", "қазір", "сейчас", "кешке", "вечер", "today", "tonight", "now", "soon"),
        "max_price": _max_price(t),
        "concepts": kw.find_concepts(q),
        "categories": kw.find_categories(q),
        "store": None,
    }
    for o in offers:
        if any(w in t for w in _short_store(o["donor_name"])):
            f["store"] = o["donor_name"]
            break

    product = bool(f["concepts"] or f["categories"])
    items = list(offers)
    similar: list[dict] = []
    if product:
        exact = [o for o in items if kw.offer_matches(o, q)]
        cats = set(f["categories"]) | {kw.CONCEPTS[c][1] for c in f["concepts"] if kw.CONCEPTS[c][1]}
        similar = [o for o in items if o not in exact and o["category"] in cats]
        items = exact
    if f["store"]:
        items = [o for o in items if o["donor_name"] == f["store"]]
        similar = [o for o in similar if o["donor_name"] == f["store"]]
    if f["free"]:
        items = [o for o in items if o["price"] == 0]
        similar = [o for o in similar if o["price"] == 0]
    if f["max_price"] is not None:
        items = [o for o in items if o["price"] <= f["max_price"]]
        similar = [o for o in similar if o["price"] <= f["max_price"]]

    def disc(o):
        return (o["price"] / o["old_price"]) if o.get("old_price") else (0 if o["price"] == 0 else 1)

    if f["discount"]:
        key = disc
    elif f["cheap"] or f["max_price"] is not None:
        key = lambda o: o["price"]  # noqa: E731
    elif f["urgent"]:
        key = lambda o: o.get("pickup_until_iso") or o.get("pickup_until_local", "")  # noqa: E731
    else:
        key = lambda o: o.get("distance_km") or 0  # noqa: E731
    items.sort(key=key)
    similar.sort(key=key)
    if f["discount"]:
        items = [o for o in items if o.get("old_price") or o["price"] == 0]
    f["similar"] = similar
    f["product"] = product
    return items, f


INFO = [
    (("сәлем", "салем", "привет", "здравствуй", "добрый день", "hello", "hi ", "қайырлы", "салам", "ассалаумағалейкум", "сәлеметсіз"),
     "Сәлеметсіз бе! Мен Qaldyq Zero көмекшісімін. Сайт пен өнімдер бойынша көмектесемін: қай жерде тегін немесе арзан өнім бар, "
     "қалай брондау керек, дүкендердің мекенжайы. Өнім атын жазыңыз, мысалы: «нан», «сүт», «жеміс»."),
    (("рахмет", "рақмет", "спасибо", "благодар", "thanks", "thank you", "raxmet", "thx"),
     "Әрқашан көмектесуге дайынмын! Тағы сұрақ болса, жаза беріңіз."),
    (("сен кім", "кто ты", "who are you", "атың кім", "как тебя зовут", "сен не"),
     "Мен — Qaldyq Zero платформасының AI көмекшісімін. Өнімдерді іздеуге, брондауға және сайтты қолдануға көмектесемін."),
    (("не істей аласың", "что умеешь", "что ты можешь", "көмектесе аласың", "помощь", "help", "көмек бер", "нені білесің"),
     "Мен мыналарға көмектесемін:\n• өнім іздеу — атын жазыңыз (нан, сүт, алма, палау...);\n• тегін, арзан, жеңілдіктегі немесе жақын өнімдер;\n"
     "• белгілі бағадан арзан өнімдер, мысалы «500 теңгеге дейін»;\n• дүкендердің мекенжайы;\n• тіркелу, брондау, бас тарту, төлем, алып кету;\n"
     "• дүкендерге: өнімді қалай қосу және беруді растау."),
    (("сайт туралы", "бұл не", "бұл сайт", "о сайте", "что это", "платформа", "qaldyq", "қалдық зеро", "о проекте", "жоба туралы", "мақсаты", "зачем", "what is", "this site", "about", "что за сайт", "о платформе"),
     "Qaldyq Zero — дүкен, кафе, наубайхана және фермерлердің бүгін сатылмай қалған, бірақ жарамды өнімдерін жеңілдікпен немесе тегін "
     "сатып алушылар мен қайырымдылық қорларына беретін платформа. Мақсаты — тамақ қалдығын азайту: тағам қоқысқа емес, адамдарға жетеді."),
    (("экология", "қалдық", "отход", "выбрас", "тастау", "food waste", "неге маңызды", "почему важно"),
     "Әлемде өндірілген тағамның шамамен үштен бірі ысырап болады. Жарамды өнімді қоқысқа тастамай, жеңілдікпен сату немесе қорға беру "
     "ақшаны да, табиғатты да үнемдейді. Әр құтқарылған килограмм «Статистика» бөлімінде есептеледі."),
    (("құпия сөз", "пароль", "ұмыт", "забыл", "password"),
     "Құпия сөзді қалпына келтіру әзірге автоматты емес. Әкімшіге хабарласыңыз немесе жаңа аккаунт ашыңыз. Кіру үшін логин мен құпия сөзді дұрыс жазыңыз (латын әріптері)."),
    (("тіркел", "регистр", "аккаунт", "зарегистр", "sign up", "тіркеу", "register", "account"),
     "Тіркелу оңай: басты беттегі «Тіркелу» батырмасы → рөліңізді таңдаңыз (сатып алушы, қайырымдылық қоры немесе дүкен/кафе) → "
     "аты, логин, құпия сөз, телефон, аудан мен көше. Содан кейін бірден «Өнімдер» бөлімі ашылады."),
    (("бас тарт", "отмен", "отказ", "cancel"),
     "Бронды «Брондарым» бөлімінде «Бас тарту» батырмасымен тоқтатуға болады — өнім басқаларға қайта қолжетімді болады, дүкенге хабарлама барады."),
    (("брон", "забронир", "резерв", "қалай аламын", "как купить", "как получить", "сатып ал", "алғым келеді", "хочу купить", "book", "reserve", "how to buy", "how do i get"),
     "Өнімді алу үшін: «Өнімдер» бөлімінен таңдаңыз → «Брондау» басыңыз → «Брондарым» бөлімінде дүкен мекенжайы мен телефоны шығады. "
     "Көрсетілген уақыт ішінде дүкенге барып алыңыз."),
    (("алып кет", "забрать", "самовывоз", "қайдан ал", "где забрать", "қашан ал", "когда забрать", "pick up", "pickup", "collect"),
     "Әр өнімнің карточкасында алып кету уақыты (мысалы «бүгін 21:00 дейін») және дүкен мекенжайы жазылған. Брондағаннан кейін сол уақыт ішінде барасыз."),
    (("жеткіз", "доставк", "курьер", "delivery", "deliver", "әкеліп бер"),
     "Жеткізу қызметі жоқ — өнімді дүкеннен өзіңіз алып кетесіз. Ең жақын дүкендерді табу үшін «Дүкендер» бөлімін немесе «Ең жақыны» сұрыптауын қолданыңыз."),
    (("төле", "төлем", "оплат", "карта", "каспи", "kaspi", "қолма-қол", "налич", "как платить", "payment", "pay"),
     "Сайтта төлем жасалмайды. Ақылы өнімнің ақысын алған кезде дүкенде тікелей төлейсіз (қолма-қол немесе дүкен қабылдайтын тәсілмен). Тегін өнімдер — тегін."),
    (("жарамдылық", "мерзім", "срок годност", "қауіпсіз", "безопас", "бұзыл", "испорч", "улан", "отрав", "сапа", "качеств", "expiry", "expire", "safe", "quality"),
     "Жарамдылық мерзімін және сақтау шарттарын дүкен өзі көрсетеді, ол өнім карточкасында жазылған. Алған кезде өнімнің күйі мен мерзімін "
     "міндетті түрде өзіңіз тексеріңіз. Мерзімі өткен ұсыныстар сайттан автоматты жасырылады."),
    (("шикі ет", "балық", "мясо", "рыба", "тыйым", "запрещ", "болмайды", "ет керек", "ет бар", "етті", "meat", "fish", "forbidden", "not allowed"),
     "Қауіпсіздік үшін шикі ет пен балықты жариялауға тыйым салынған. Нан-тоқаш, жеміс-көкөніс, сүт өнімдері, дайын тағам, жарма және сусындар рұқсат етілген."),
    (("қайырымдылық", "благотвор", "фонд", "қор ", "мұқтаж", "нуждающ", "charity"),
     "Қайырымдылық қорлары «Қайырымдылық» рөлімен тіркеледі. Оларға тегін өнімдер ұсынылады, жаңа ұсыныс шыққанда хабарлама келеді. "
     "Дүкендер «Жақын алушылар» тізімінде қорларды бірінші көреді."),
    (("өнім қос", "қалай қосам", "жариял", "добав", "выставить", "продать", "сатқым", "дүкен иесі", "владелец", "ұсыныс жаса", "қалай сатам", "add a product", "add product", "publish", "sell"),
     "Дүкен ретінде «Жаңа ұсыныс» бөліміне өтіңіз. Суретті жүктеңіз немесе бір сөйлеммен жазыңыз, мысалы: «20 дана нан, 150 ₸ орнына 300 ₸, 21:00 дейін» — "
     "AI форманы өзі толтырады. Жарамдылық мерзімі мен сақтау шартын өзіңіз енгізіп, «Жариялау» басасыз."),
    (("растау", "берілді", "подтверд", "выдал", "бронь келсе", "бронь келді"),
     "Бронь келгенде «Ұсыныстарым» бөлімінде кім броньдағаны көрінеді. Сатып алушы келіп алған соң «Берілді» батырмасын басыңыз — статистика жаңарады."),
    (("хабарлама", "уведомл", "notification", "оповещ"),
     "Хабарламалар «Хабарламалар» бөлімінде. Жақын маңда жаңа өнім шыққанда, бронь расталғанда немесе бас тартылғанда хабарлама келеді."),
    (("статистика", "қанша құтқар", "сколько спас", "нәтиже"),
     "«Статистика» бөлімінде құтқарылған тағамның салмағы (кг), берілген ұсыныстар саны және санаттар бойынша диаграмма бар."),
    (("сүзгі", "фильтр", "filter", "сұрыпта", "сортир"),
     "«Өнімдер» бөлімінде сол жақта сүзгілер бар: қашықтық (1–10 км), баға (тек тегін, от/до), санат, дүкен түрі және нақты дүкен. "
     "Жоғарыда сұрыптау: ең жақыны, ең арзаны, үлкен жеңілдік, тез алу керек, жаңалары."),
    (("байланыс", "поддержк", "қолдау", "контакт", "support", "әкімші", "админ", "contact"),
     "Әр дүкеннің телефоны «Дүкендер» бөлімінде және брондағаннан кейін «Брондарым» бөлімінде көрінеді. Сайт бойынша сұрақтарды осы чатқа жаза беріңіз."),
]


def _stores_text(offers: list[dict]) -> str:
    seen: dict[str, list] = {}
    for o in offers:
        seen.setdefault(o["donor_name"], [o.get("donor_address") or "", o.get("distance_km"), 0])[2] += 1
    if not seen:
        return L("no_stores")
    lines = [f'• {I.store(n)} — {I.address(a)}' + (f', {d:.1f} {L("km")}' if d is not None else "") + f' ({L("n_products", n=c)})'
             for n, (a, d, c) in seen.items()]
    return L("stores_head") + "\n" + "\n".join(lines[:8])


def _summary(offers: list[dict]) -> str:
    by: dict[str, int] = {}
    for o in offers:
        by[o["category"]] = by.get(o["category"], 0) + 1
    free = sum(1 for o in offers if o["price"] == 0)
    parts = [f'{I.cat(c)} — {n}' for c, n in sorted(by.items(), key=lambda x: -x[1])]
    return (L("summary", n=len(offers), f=free) + "\n• " + "\n• ".join(parts) + "\n" + L("summary_tail")) if offers else L("no_products")


def _chat_demo(q: str, offers: list[dict]) -> tuple[str, list[int]]:
    t = kw.norm(q)
    has = lambda *ws: any(kw.has_word(w, t) for w in ws)  # noqa: E731
    items, f = _match_products(q, offers)
    info = [text if I.lang() == "kk" else I.INFO_TR[i][0 if I.lang() == "ru" else 1]
            for i, (words, text) in enumerate(INFO) if has(*words)]

    shopping = f["product"] or f["store"] or f["free"] or f["cheap"] or f["discount"] or f["near"] or f["max_price"] is not None or f["urgent"]
    if has("рецепт", "не пісір", "что приготов", "тамақ пісір", "не жасауға", "recipe", "как приготов", "қалай пісір", "cook", "what can i make"):
        return _recipes(offers)
    # Дүкендер тізімі / мекенжай
    if not f["product"] and not f["store"] and has("дүкен", "магазин", "кафе", "мекенжай", "адрес", "где наход", "қайда орналас", "наубайхана", "пекарн", "store", "shop", "address", "bakery", "cafe"):
        return _stores_text(offers), []
    # Ассортимент
    if not shopping and has("не бар", "что есть", "қандай өнім", "ассортимент", "қанша өнім", "сколько", "санат", "барлық өнім", "все товары", "what do you have", "what's available", "how many"):
        return _summary(offers), [o["id"] for o in offers[:3]]

    if shopping and not (info and not f["product"] and not f["free"] and not f["discount"] and not f["store"]):
        what = []
        if f["concepts"]:
            what.append(", ".join(I.concept(c, kw.CONCEPTS[c][0]) for c in f["concepts"][:3]))
        elif f["categories"]:
            what.append(", ".join(I.cat(c).lower() for c in f["categories"][:2]))
        mods, after = [], []
        if f["free"]:
            mods.append(L("free_mod"))
        if f["max_price"] is not None:
            (mods if I.lang() == "kk" else after).append(L("upto", n=f'{f["max_price"]:g}'))
        if f["discount"]:
            mods.append(L("discount_mod"))
        label = " ".join(mods + (what or [L("products")]) + after)
        where = L("where", s=I.store(f["store"])).replace("««", "«").replace("»»", "»") if f["store"] else ""
        store_head = f'{I.store(f["store"])} — ' if f["store"] else ""
        head = "\n".join(info) + "\n\n" if info else ""
        if items:
            order = (L("o_cheap") if (f["cheap"] or f["max_price"] is not None) else
                     L("o_disc") if f["discount"] else L("o_urgent") if f["urgent"] else L("o_near"))
            lab = (label[:1].upper() + label[1:]) if not store_head else label
            txt = head + store_head + L("found", label=lab, n=len(items), order=order) + "\n" + "\n".join(_line(o) for o in items[:5])
            if len(items) > 5:
                txt += "\n" + L("more", n=len(items) - 5)
            extra = f["similar"][:max(0, 4 - len(items))] if len(items) < 4 else []
            if extra:
                txt += "\n" + L("similar_too") + "\n" + "\n".join(_line(o) for o in extra)
            txt += "\n" + L("click")
            return txt, [o["id"] for o in (items[:5] + extra)][:6]
        if f["similar"]:
            sim = f["similar"][:4]
            txt = head + L("not_exact", label=label, where=where) + "\n" + "\n".join(_line(o) for o in sim)
            return txt, [o["id"] for o in sim]
        alt = sorted(offers, key=lambda o: o.get("distance_km") or 0)[:3]
        txt = head + L("none", label=label, where=where)
        if alt:
            txt += "\n" + L("nearby_now") + "\n" + "\n".join(_line(o) for o in alt)
        return txt, [o["id"] for o in alt]

    if info:
        return "\n\n".join(info[:2]), []

    # Соңғы әрекет: өнім атауларымен сөз сәйкестігі
    words = re.findall(r"\w{3,}", t)
    found = [o for o in offers if any(kw.has_word(w[:5], kw.norm(f'{o["title"]} {o["donor_name"]}')) for w in words)]
    if found:
        return L("found_words") + "\n" + "\n".join(_line(o) for o in found[:5]), [o["id"] for o in found[:5]]
    if has("бар ма", "барма", "бар ма екен", "есть", "керек", "нужн", "хочу", "іздеймін", "ищу", "қайда", "где", "сатыла", "продаёт", "продает",
           "is there", "do you have", "need", "want", "looking for", "where"):
        alt = sorted(offers, key=lambda o: o.get("distance_km") or 0)[:4]
        txt = L("not_on_platform")
        if alt:
            txt += "\n" + L("nearby_now") + "\n" + "\n".join(_line(o) for o in alt)
        return txt, [o["id"] for o in alt]
    return L("fallback"), []


RECIPES = [
    ("Қызанақ-қияр салаты", ["tomato", "cucumber", "salad"], "Қызанақ пен қиярды турап, тұз, өсімдік майы немесе қаймақ қосыңыз. 5 минутта дайын."),
    ("Пісірілген алма", ["apple"], "Алманың өзегін алып, ішіне бал немесе қант пен даршын салып, 180°C пеште 20–25 минут пісіріңіз."),
    ("Банан смузиі", ["banana", "yogurt", "milk", "ayran"], "Банан мен йогуртты (немесе сүт/айранды) блендерде араластырыңыз. Пісіп кеткен банан тіпті тәттірек болады."),
    ("Картоп пюресі", ["potato", "milk", "butter"], "Картопты қайнатып, ыстық сүт пен сары май қосып езіңіз. Тұзын келтіріңіз."),
    ("Сүтті гречка", ["buckwheat", "milk"], "Гречканы суда пісіріп, үстіне жылы сүт құйыңыз. Таңғы асқа тамаша."),
    ("Нан тосттары", ["bread", "cheese", "cream"], "Кешегі нанды тілімдеп, табада немесе пеште қызартыңыз; үстіне ірімшік немесе қаймақ жағыңыз. Ескі нан тастауға кетпейді."),
    ("Ірімшік пен қаймақ таңғы асы", ["cheese", "cream", "fruit"], "Үй ірімшігіне қаймақ, жеміс немесе бал қосыңыз."),
]


def _recipes(offers: list[dict]) -> tuple[str, list[int]]:
    """Қазір бар өнімдерден жасауға болатын қарапайым рецепт идеялары."""
    have: dict[str, list[dict]] = {}
    for o in offers:
        for c in kw.find_concepts(f'{o["title"]} {o["description"]}'):
            have.setdefault(c, []).append(o)
    picked, ids = [], []
    for idx, (name, need, how) in enumerate(RECIPES):
        if I.lang() != "kk":
            r = I.RECIPES_TR[idx]
            name, how = (r[0], r[1]) if I.lang() == "ru" else (r[2], r[3])
        avail = [c for c in need if c in have]
        if avail:
            prods = [have[c][0] for c in avail[:2]]
            picked.append(f"• {name}: {how}\n  {L('from_site')}: " + ", ".join(f'#{p["id"]} {I.title(p["title"])} ({_price(p)})' for p in prods))
            ids += [p["id"] for p in prods if p["id"] not in ids]
        if len(picked) == 3:
            break
    if not picked:
        return L("recipes_none"), []
    return L("recipes_head") + "\n" + "\n".join(picked), ids[:5]
