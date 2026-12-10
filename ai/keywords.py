"""Өнімдерге арналған кілт сөздер мен синонимдер (қазақша, орысша, ағылшынша).

Бір «ұғымға» (concept) бірнеше сөз сәйкес келеді: пайдаланушы «нан», «хлеб», «bread»
немесе «батон» деп жазса да, нан-тоқаш өнімдері табылады. Сөздер түбір түрінде
жазылған, сондықтан «нанды», «нандар», «хлеба» сияқты формалар да сәйкес келеді.
"""
import re

# ұғым: (атауы қазақша, санат немесе None, [синонимдер/түбірлер])
CONCEPTS: dict[str, tuple[str, str | None, list[str]]] = {
    # ---- Нан-тоқаш ----
    "bread": ("нан", "bakery", ["нан", "хлеб", "батон", "буханк", "bread", "лепеш", "лепёш", "таба нан", "бородин", "багет", "baguette", "loaf"]),
    "rye": ("қара нан", "bakery", ["қара бидай", "қара нан", "ржан", "черный хлеб", "чёрный хлеб", "rye"]),
    "pastry": ("тоқаш", "bakery", ["тоқаш", "булоч", "булк", "сдоб", "даршын", "корица", "синнабон", "cinnamon", "bun", "плюшк", "ватрушк"]),
    "croissant": ("круассан", "bakery", ["круасс", "croissant", "кругасан"]),
    "cake": ("тәтті тоқаш", "bakery", ["маффин", "кекс", "muffin", "торт", "пирожн", "пирог", "бәліш", "cake", "десерт", "тәтті", "сладк", "печень", "печенье", "cookie", "вафл", "пончик", "донат"]),
    "samsa": ("самса", "bakery", ["самса", "самсы", "пирожок", "беляш", "чебурек"]),
    "baursak": ("бауырсақ", "bakery", ["бауырсақ", "баурсак", "бауырсак"]),
    # ---- Сүт өнімдері ----
    "milk": ("сүт", "dairy", ["сүт", "молок", "milk", "сиыр сүт"]),
    "ayran": ("айран", "dairy", ["айран", "кефир", "kefir", "қатық", "катык", "ряженк", "шұбат", "шубат", "қымыз", "кумыс"]),
    "yogurt": ("йогурт", "dairy", ["йогурт", "yogurt", "yoghurt", "йогур"]),
    "cheese": ("ірімшік", "dairy", ["ірімшік", "иримшик", "творог", "сыр", "cheese", "сүзбе", "сузбе", "құрт", "курт"]),
    "cream": ("қаймақ", "dairy", ["қаймақ", "каймак", "сметан", "сливк", "cream", "кілегей"]),
    "butter": ("сары май", "dairy", ["сары май", "сливочное масло", "butter"]),
    # ---- Жеміс-көкөніс ----
    "fruit": ("жеміс", "fruits_veg", ["жеміс", "фрукт", "fruit", "жидек", "ягод"]),
    "vegetable": ("көкөніс", "fruits_veg", ["көкөніс", "овощ", "vegetable", "зелен", "көк шөп"]),
    "apple": ("алма", "fruits_veg", ["алма", "яблок", "apple", "апорт"]),
    "banana": ("банан", "fruits_veg", ["банан", "banana"]),
    "orange": ("апельсин", "fruits_veg", ["апельсин", "мандарин", "orange", "цитрус", "лимон"]),
    "tomato": ("қызанақ", "fruits_veg", ["қызанақ", "помидор", "томат", "tomato"]),
    "cucumber": ("қияр", "fruits_veg", ["қияр", "огур", "cucumber"]),
    "potato": ("картоп", "fruits_veg", ["картоп", "картош", "картофел", "potato"]),
    "carrot": ("сәбіз", "fruits_veg", ["сәбіз", "сабиз", "морков", "carrot"]),
    "onion": ("пияз", "fruits_veg", ["пияз", "лук", "onion"]),
    "cabbage": ("қырыққабат", "fruits_veg", ["қырыққабат", "капуст", "cabbage"]),
    # ---- Дайын тағам ----
    "meal": ("дайын тағам", "ready_meals", ["дайын тағам", "тамақ", "еда", "обед", "түскі ас", "кешкі ас", "ужин", "ланч", "lunch", "порция", "горяч", "ыстық тағам"]),
    "plov": ("палау", "ready_meals", ["палау", "плов", "pilaf", "plov"]),
    "lagman": ("лағман", "ready_meals", ["лағман", "лагман", "лапш", "noodle"]),
    "salad": ("салат", "ready_meals", ["салат", "salad"]),
    "soup": ("сорпа", "ready_meals", ["сорпа", "суп", "борщ", "soup", "шорпа"]),
    "sandwich": ("сэндвич", "ready_meals", ["сэндвич", "сендвич", "бутерброд", "sandwich", "бургер", "шаурм", "донер", "лаваш"]),
    "chicken": ("тауық", "ready_meals", ["тауық", "курица", "куриц", "chicken"]),
    "manti": ("манты", "ready_meals", ["манты", "манти", "пельмен", "тұшпара", "чучпара", "вареник"]),
    "beshbarmak": ("бешбармақ", "ready_meals", ["бешбармақ", "бешбармак", "мясо", "ет тағам"]),
    # ---- Құрғақ тағам ----
    "buckwheat": ("гречка", "dry_goods", ["гречк", "гречнев", "қарақұмық", "buckwheat"]),
    "rice": ("күріш", "dry_goods", ["күріш", "рис", "rice"]),
    "pasta": ("макарон", "dry_goods", ["макарон", "паста", "pasta", "спагетти", "кеспе"]),
    "flour": ("ұн", "dry_goods", ["ұн ", "мука", "flour"]),
    "groats": ("жарма", "dry_goods", ["жарма", "крупа", "круп", "сұлы", "овсян", "геркулес", "пшено", "тары", "oat"]),
    "sugar": ("қант", "dry_goods", ["қант", "сахар", "sugar", "тұз", "соль"]),
    # ---- Сусындар ----
    "juice": ("шырын", "drinks", ["шырын", "сок", "juice", "нектар", "морс", "компот"]),
    "drink": ("сусын", "drinks", ["сусын", "напит", "drink", "лимонад", "газировк", "кола", "cola", "су ", "вода", "water"]),
    "tea": ("шай", "drinks", ["шай", "чай", "tea", "кофе", "coffee", "какао"]),
}

# Санат атауларының өзі де кілт сөз
CATEGORY_WORDS: dict[str, list[str]] = {
    "bakery": ["нан-тоқаш", "наубайхана", "пекарн", "выпечк", "bakery", "тоқаш"],
    "fruits_veg": ["жеміс-көкөніс", "овощи", "фрукты", "жеміс", "көкөніс"],
    "dairy": ["сүт өнім", "молочн", "dairy"],
    "ready_meals": ["дайын тағам", "готов", "кафе тағам"],
    "dry_goods": ["құрғақ", "бакалея", "жарма", "крупы"],
    "drinks": ["сусын", "напитки", "drinks"],
}


def norm(text: str) -> str:
    return " " + re.sub(r"\s+", " ", (text or "").lower().replace("ё", "е")) + " "


_RX: dict[str, re.Pattern] = {}


def has_word(word: str, text_norm: str) -> bool:
    """Сөз (түбір) мәтінде сөздің басынан басталса — True.

    Қысқа сөздер (≤3 әріп) тек толық сөз немесе 3 әріпке дейінгі жалғаумен сәйкес келеді,
    сонда «сок» сөзі «высокий» ішінен, «чай» сөзі «случай» ішінен табылмайды.
    """
    w = word.strip().lower().replace("ё", "е")
    if not w:
        return False
    rx = _RX.get(w)
    if rx is None:
        tail = r"\w{0,3}(?!\w)" if len(w) <= 3 else ""
        rx = _RX[w] = re.compile(r"(?<!\w)" + re.escape(w) + tail)
    return bool(rx.search(text_norm))


def find_concepts(text: str) -> list[str]:
    """Мәтінде кездесетін өнім ұғымдарының тізімі."""
    t = norm(text)
    return [key for key, (_, _, words) in CONCEPTS.items() if any(has_word(w, t) for w in words)]


def find_categories(text: str) -> list[str]:
    t = norm(text)
    return [c for c, words in CATEGORY_WORDS.items() if any(has_word(w, t) for w in words)]


def search_terms(text: str) -> tuple[list[str], list[str]]:
    """Іздеу үшін: (атау/сипаттамада ізделетін сөздер, сәйкес санаттар).

    Ұғым табылса — оның барлық синонимдері қайтарылады. «Жалпы» ұғымдар
    (жеміс, көкөніс, тағам, сусын) бүкіл санатты қамтиды.
    """
    concepts = find_concepts(text)
    terms: list[str] = []
    cats: list[str] = list(find_categories(text))
    broad = {"fruit", "vegetable", "meal", "drink"}
    for c in concepts:
        _, cat, words = CONCEPTS[c]
        if c in broad:  # «жеміс», «тағам» сияқты жалпы сөздер — бүкіл санат
            if cat and cat not in cats:
                cats.append(cat)
            continue
        terms.extend(w.strip() for w in words if len(w.strip()) >= 2)
    return list(dict.fromkeys(terms)), cats


def offer_matches(offer: dict, text: str) -> bool:
    """Ұсыныс мәтіндегі өнім ұғымына сәйкес пе (чат үшін)."""
    terms, cats = search_terms(text)
    if not terms and not cats:
        return False
    hay = norm(f'{offer.get("title", "")} {offer.get("description", "")}')
    if offer.get("category") in cats:
        return True
    return any(has_word(t, hay) for t in terms)
