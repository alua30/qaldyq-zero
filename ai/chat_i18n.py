"""Чат-көмекшінің демо жауаптарына арналған аудармалар (қазақша / орысша / ағылшынша)."""
import contextvars
import re

LANG: contextvars.ContextVar[str] = contextvars.ContextVar("lang", default="kk")
_IX = {"kk": 0, "ru": 1, "en": 2}


def lang() -> str:
    return LANG.get()


def pick(kk: str, ru: str, en: str) -> str:
    return (kk, ru, en)[_IX.get(lang(), 0)]


# Үлгілер: кілт → (kk, ru, en)
TXT = {
    "free": ("тегін", "бесплатно", "free"),
    "was": ("бұрын", "было", "was"),
    "km": ("км", "км", "km"),
    "products": ("өнімдер", "продукты", "products"),
    "free_mod": ("тегін", "бесплатные", "free"),
    "upto": ("{n} ₸-ге дейінгі", "до {n} ₸", "under {n} ₸"),
    "discount_mod": ("жеңілдіктегі", "со скидкой", "discounted"),
    "found": ("{label}: табылды {n}, {order}.", "{label}: найдено {n}, {order}.", "{label}: {n} found, {order}."),
    "o_cheap": ("ең арзанынан бастап", "сначала дешёвые", "cheapest first"),
    "o_disc": ("жеңілдігі көбінен бастап", "сначала с большей скидкой", "biggest discount first"),
    "o_urgent": ("уақыты аз қалғанынан бастап", "сначала те, что скоро закончатся", "ending soonest first"),
    "o_near": ("жақыннан алысқа", "от ближних к дальним", "nearest first"),
    "more": ("...тағы {n}. Барлығын «Өнімдер» бөлімінде көресіз.", "...ещё {n}. Все — в разделе «Продукты».", "...{n} more. See them all in Products."),
    "similar_too": ("Ұқсас өнімдер де бар:", "Есть и похожие продукты:", "Similar products too:"),
    "click": ("Толық ақпарат пен брондау үшін өнімді басыңыз.", "Нажмите на продукт, чтобы увидеть детали и забронировать.", "Click a product for details and booking."),
    "not_exact": ("Дәл «{label}» қазір{where} табылмады. Бірақ ұқсас өнімдер бар:", "Именно «{label}» сейчас{where} нет. Но есть похожие:", "No “{label}” right now{where}. But there are similar products:"),
    "none": ("Өкінішке қарай, қазір «{label}»{where} жоқ. Кейінірек қайта қараңыз — жаңа өнімдер күн сайын қосылады.",
             "К сожалению, сейчас «{label}»{where} нет. Загляните позже — новые продукты появляются каждый день.",
             "Sorry, there's no “{label}”{where} right now. Check back later — new products are added every day."),
    "where": (" «{s}» дүкенінде", " в «{s}»", " at {s}"),
    "nearby_now": ("Жақын маңда қазір мыналар бар:", "Рядом сейчас есть:", "Nearby right now:"),
    "no_stores": ("Қазір өнімі бар дүкен жоқ.", "Сейчас нет магазинов с продуктами.", "No stores have products right now."),
    "stores_head": ("Өнімі бар дүкендер (жақыннан алысқа):", "Магазины с продуктами (от ближних к дальним):", "Stores with products (nearest first):"),
    "n_products": ("{n} өнім", "{n} прод.", "{n} items"),
    "summary": ("Қазір {n} өнім бар, оның {f}-і тегін.", "Сейчас {n} продуктов, из них {f} бесплатно.", "There are {n} products now, {f} of them free."),
    "summary_tail": ("Керек өнімнің атын жазыңыз — тауып беремін.", "Напишите название нужного продукта — найду.", "Type the product you need and I'll find it."),
    "no_products": ("Қазір қолжетімді өнім жоқ.", "Сейчас доступных продуктов нет.", "No products are available right now."),
    "found_words": ("Сұрауыңыз бойынша табылғандар:", "По вашему запросу найдено:", "Here's what I found:"),
    "not_on_platform": ("Өкінішке қарай, сұраған өніміңіз қазір платформада жоқ. Дүкендер жаңа өнімдерді күн сайын қосады — «Хабарламалар» бөлімін қадағалаңыз.",
                        "К сожалению, такого продукта сейчас на платформе нет. Магазины добавляют новые продукты каждый день — следите за уведомлениями.",
                        "Sorry, that product isn't on the platform right now. Stores add new products every day — keep an eye on your notifications."),
    "fallback": ("Бұл сұраққа демо режимде нақты жауап бере алмаймын. Мен өнімдер мен сайт бойынша көмектесемін — мысалы, сұраңыз:\n"
                 "• «нан бар ма?», «сүт керек», «жеміс»\n• «тегін өнімдер», «500 теңгеге дейін», «жеңілдіктер»\n"
                 "• «ең жақын дүкен», «қалай брондаймын?», «төлем қалай?»\n(Кез келген сұраққа толық жауап алу үшін ANTHROPIC_API_KEY қосыңыз.)",
                 "В демо-режиме я не могу точно ответить на этот вопрос. Я помогаю с продуктами и сайтом — например, спросите:\n"
                 "• «есть хлеб?», «нужно молоко», «фрукты»\n• «бесплатные продукты», «до 500 тенге», «скидки»\n"
                 "• «ближайший магазин», «как забронировать?», «как оплатить?»\n(Чтобы получать ответы на любые вопросы, добавьте ANTHROPIC_API_KEY.)",
                 "I can't answer that precisely in demo mode. I help with products and the site — for example, ask:\n"
                 "• “is there bread?”, “I need milk”, “fruit”\n• “free products”, “under 500 tenge”, “discounts”\n"
                 "• “nearest store”, “how do I book?”, “how do I pay?”\n(Add ANTHROPIC_API_KEY to get answers to any question.)"),
    "recipes_head": ("Қазір сайттағы өнімдерден жасауға болатын қарапайым тағамдар:", "Простые блюда из продуктов, которые сейчас есть на сайте:", "Simple dishes you can make from products on the site now:"),
    "recipes_none": ("Қазір рецептке лайық өнімдер аз. Кейінірек қайта сұраңыз.", "Сейчас мало подходящих продуктов. Спросите позже.", "There aren't many suitable products right now. Ask again later."),
    "from_site": ("Сайттан", "С сайта", "On the site"),
    "ask": ("Сұрағыңызды жазыңыз.", "Напишите ваш вопрос.", "Please type your question."),
}


def L(key: str, **kw) -> str:
    return pick(*TXT[key]).format(**kw)


CATS = {
    "bakery": ("Нан-тоқаш өнімдері", "Хлеб и выпечка", "Bread & bakery"),
    "fruits_veg": ("Жеміс-көкөніс", "Овощи и фрукты", "Fruit & vegetables"),
    "dairy": ("Сүт өнімдері", "Молочные продукты", "Dairy"),
    "ready_meals": ("Дайын тағамдар", "Готовая еда", "Ready meals"),
    "dry_goods": ("Жарма, құрғақ тағам", "Крупы и бакалея", "Grains & dry goods"),
    "drinks": ("Сусындар", "Напитки", "Drinks"),
    "other": ("Басқа", "Другое", "Other"),
}


def cat(c: str) -> str:
    return pick(*CATS.get(c, (c, c, c)))


# Ұғым атаулары (keywords.CONCEPTS кілттері)
CONCEPT_NAMES = {
    "bread": ("хлеб", "bread"), "rye": ("ржаной хлеб", "rye bread"), "pastry": ("выпечка", "pastries"), "croissant": ("круассаны", "croissants"),
    "cake": ("сладкая выпечка", "sweet bakes"), "samsa": ("самса", "samsa"), "baursak": ("баурсаки", "baursaks"),
    "milk": ("молоко", "milk"), "ayran": ("айран / кефир", "ayran / kefir"), "yogurt": ("йогурт", "yoghurt"), "cheese": ("творог / сыр", "cottage cheese"),
    "cream": ("сметана", "sour cream"), "butter": ("масло", "butter"), "fruit": ("фрукты", "fruit"), "vegetable": ("овощи", "vegetables"),
    "apple": ("яблоки", "apples"), "banana": ("бананы", "bananas"), "orange": ("апельсины", "oranges"), "tomato": ("помидоры", "tomatoes"),
    "cucumber": ("огурцы", "cucumbers"), "potato": ("картофель", "potatoes"), "carrot": ("морковь", "carrots"), "onion": ("лук", "onions"),
    "cabbage": ("капуста", "cabbage"), "meal": ("готовая еда", "ready meals"), "plov": ("плов", "pilaf"), "lagman": ("лагман", "lagman"),
    "salad": ("салат", "salad"), "soup": ("суп", "soup"), "sandwich": ("сэндвичи", "sandwiches"), "chicken": ("курица", "chicken"),
    "manti": ("манты", "manti"), "beshbarmak": ("бешбармак", "beshbarmak"), "buckwheat": ("гречка", "buckwheat"), "rice": ("рис", "rice"),
    "pasta": ("макароны", "pasta"), "flour": ("мука", "flour"), "groats": ("крупы", "grains"), "sugar": ("сахар", "sugar"),
    "juice": ("сок", "juice"), "drink": ("напитки", "drinks"), "tea": ("чай / кофе", "tea / coffee"),
}


def concept(key: str, kk_name: str) -> str:
    if lang() == "kk":
        return kk_name
    ru, en = CONCEPT_NAMES.get(key, (kk_name, kk_name))
    return ru if lang() == "ru" else en


# Демо өнім атаулары
TITLES = {
    "Бүгінгі ақ нан": ("Белый хлеб (сегодняшний)", "Today's white bread"),
    "Круассан (ассорти)": ("Круассаны (ассорти)", "Croissants (assorted)"),
    "Қара бидай наны": ("Ржаной хлеб", "Rye bread"),
    "Палау (порциялық)": ("Плов (порционный)", "Pilaf (portions)"),
    "Лағман": ("Лагман", "Lagman"),
    "Көкөніс салаты": ("Овощной салат", "Vegetable salad"),
    "Айран 1 л": ("Айран 1 л", "Ayran 1 L"),
    "Йогурт (жеміс қосылған)": ("Йогурт (с фруктами)", "Fruit yoghurt"),
    "Гречка 900 г": ("Гречка 900 г", "Buckwheat 900 g"),
    "Апельсин шырыны 1 л": ("Апельсиновый сок 1 л", "Orange juice 1 L"),
    "Алма (Апорт)": ("Яблоки (Апорт)", "Apples (Aport)"),
    "Қызанақ": ("Помидоры", "Tomatoes"),
    "Банан": ("Бананы", "Bananas"),
    "Картоп": ("Картофель", "Potatoes"),
    "Сиыр сүті 1 л": ("Коровье молоко 1 л", "Cow's milk 1 L"),
    "Ірімшік (үй)": ("Творог (домашний)", "Cottage cheese (homemade)"),
    "Қаймақ": ("Сметана", "Sour cream"),
    "Даршын тоқашы": ("Булочка с корицей", "Cinnamon roll"),
    "Сэндвич (тауық)": ("Сэндвич (курица)", "Chicken sandwich"),
    "Маффин": ("Маффин", "Muffin"),
}


def title(t: str) -> str:
    if lang() == "kk" or t not in TITLES:
        return t
    return TITLES[t][0 if lang() == "ru" else 1]


_TR = dict(zip("абвгғдеёжзийкқлмнңоөпрстуұүфхһцчшщъыіьэюя",
               ["a", "b", "v", "g", "g", "d", "e", "yo", "zh", "z", "i", "i", "k", "k", "l", "m", "n", "ng", "o", "o", "p", "r", "s", "t",
                "u", "u", "u", "f", "kh", "h", "ts", "ch", "sh", "sch", "", "y", "i", "", "e", "yu", "ya"]))


BRAND_EN = {"Центр лагмана и плова": "Lagman & Plov Center", "Буlки": "Bulki"}


def translit(s: str) -> str:
    if s in BRAND_EN:
        return BRAND_EN[s]
    out = []
    for ch in s:
        low = ch.lower()
        r = _TR.get(low, ch)
        out.append(r.capitalize() if ch != low and r else r)
    return "".join(out)


_STORE_TYPES = [("жеміс-көкөніс дүкені", "Овощной магазин", "Greengrocer"), ("наубайханасы", "Пекарня", "Bakery"), ("кафесі", "Кафе", "Café"),
                ("кофейнясы", "Кофейня", "Coffee shop"), ("фермер шаруашылығы", "Фермерское хозяйство", "Farm"), ("дүкені", "Магазин", "Store"),
                ("қайырымдылық қоры", "Благотворительный фонд", "Charity foundation"), ("қоры", "Фонд", "Foundation")]


def store(name: str) -> str:
    if lang() == "kk":
        return name
    m = re.match(r"«([^»]+)» (.+)$", name)
    if not m:
        return name if lang() == "ru" else translit(name)
    for kk, ru, en in _STORE_TYPES:
        if m.group(2) == kk:
            return f"{ru} «{m.group(1)}»" if lang() == "ru" else f"{translit(m.group(1))} {en}"
    return name


_DISTRICTS = {"Алматы ауданы": ("Алматинский район", "Almaty district"), "Байқоңыр ауданы": ("район Байконыр", "Baikonyr district"),
              "Есіл ауданы": ("Есильский район", "Yesil district"), "Сарыарқа ауданы": ("район Сарыарка", "Saryarka district"),
              "Нұра ауданы": ("район Нура", "Nura district")}


def address(a: str) -> str:
    a = (a or "").replace("Астана, ", "")
    if lang() == "kk":
        return a
    i = 0 if lang() == "ru" else 1
    for k, v in _DISTRICTS.items():
        a = a.replace(k, v[i])

    def street(m):
        name, kind = m.group(1), m.group(2)
        if lang() == "ru":
            return f'{"пр." if kind == "даңғылы" else "ул."} {name}'
        return f'{translit(name)} {"Ave" if kind == "даңғылы" else "St"}'
    a = re.sub(r"([А-ЯӘҒҚҢӨҰҮҺІ][\w-]*(?: [\w-]+)?) (даңғылы|көшесі)", street, a)
    return a.replace("ТЦ Астана Молл", "Astana Mall") if lang() == "en" else a


# INFO жауаптарының аудармасы (ai.INFO тізімімен бірдей ретте): (ru, en)
INFO_TR = [
    ("Здравствуйте! Я помощник Qaldyq Zero. Помогу с сайтом и продуктами: где есть бесплатные или дешёвые продукты, как забронировать, адреса магазинов. "
     "Напишите название продукта, например: «хлеб», «молоко», «фрукты».",
     "Hello! I'm the Qaldyq Zero assistant. I can help with the site and products: where to find free or cheap food, how to book, store addresses. "
     "Type a product name, for example “bread”, “milk” or “fruit”."),
    ("Всегда рад помочь! Если будут ещё вопросы — пишите.", "Happy to help! Ask me anything else any time."),
    ("Я AI-помощник платформы Qaldyq Zero. Помогаю искать продукты, бронировать и пользоваться сайтом.",
     "I'm the AI assistant of the Qaldyq Zero platform. I help you find products, book them and use the site."),
    ("Я могу помочь с:\n• поиском продуктов — напишите название (хлеб, молоко, яблоки, плов...);\n• бесплатными, дешёвыми, со скидкой или ближайшими продуктами;\n"
     "• продуктами дешевле заданной цены, например «до 500 тенге»;\n• адресами магазинов;\n• регистрацией, бронью, отменой, оплатой и самовывозом;\n"
     "• для магазинов: как добавить продукт и подтвердить выдачу.",
     "I can help with:\n• finding products — type a name (bread, milk, apples, pilaf...);\n• free, cheap, discounted or nearby products;\n"
     "• products under a price, e.g. “under 500 tenge”;\n• store addresses;\n• signing up, booking, cancelling, payment and pick-up;\n"
     "• for stores: adding a product and confirming hand-over."),
    ("Qaldyq Zero — платформа, где магазины, кафе, пекарни и фермеры отдают непроданные сегодня, но качественные продукты со скидкой или бесплатно "
     "покупателям и благотворительным фондам. Цель — сократить пищевые отходы: еда попадает к людям, а не в мусор.",
     "Qaldyq Zero is a platform where stores, cafés, bakeries and farmers pass on today's unsold but good food — discounted or free — "
     "to buyers and charities. The goal is to reduce food waste: food goes to people, not to the bin."),
    ("В мире пропадает примерно треть произведённой еды. Если не выбрасывать качественные продукты, а продавать со скидкой или отдавать фондам, "
     "экономятся и деньги, и природа. Каждый спасённый килограмм учитывается в разделе «Статистика».",
     "Roughly a third of the world's food goes to waste. Selling good food at a discount or giving it to charities instead of throwing it away "
     "saves money and the environment. Every kilogram saved is counted in Statistics."),
    ("Автоматического восстановления пароля пока нет. Обратитесь к администратору или создайте новый аккаунт. Логин и пароль вводятся латиницей.",
     "Automatic password recovery isn't available yet. Contact the administrator or create a new account. Use Latin letters for the username and password."),
    ("Регистрация простая: кнопка «Регистрация» на главной → выберите роль (покупатель, благотворительный фонд или магазин/кафе) → "
     "имя, логин, пароль, телефон, район и улица. После этого сразу откроется раздел «Продукты».",
     "Signing up is easy: press “Sign up” on the home page → choose a role (buyer, charity or store/café) → "
     "name, username, password, phone, district and street. The Products page opens right after."),
    ("Бронь можно отменить в разделе «Мои брони» кнопкой «Отменить» — продукт снова станет доступен другим, а магазин получит уведомление.",
     "You can cancel a booking in “My bookings” with the “Cancel” button — the product becomes available again and the store is notified."),
    ("Чтобы получить продукт: выберите его в разделе «Продукты» → нажмите «Забронировать» → в разделе «Мои брони» появятся адрес и телефон магазина. "
     "Заберите продукт в указанное время.",
     "To get a product: choose it in Products → press “Book” → the store's address and phone appear in “My bookings”. "
     "Pick it up within the stated time."),
    ("В карточке каждого продукта указано время самовывоза (например «сегодня до 21:00») и адрес магазина. После брони приходите в это время.",
     "Each product card shows the pick-up time (e.g. “today by 21:00”) and the store address. After booking, come within that time."),
    ("Доставки нет — продукт вы забираете из магазина сами. Чтобы найти ближайшие магазины, откройте раздел «Магазины» или сортировку «Ближайшие».",
     "There's no delivery — you pick the product up from the store yourself. To find the nearest stores, open Stores or sort by “Nearest”."),
    ("На сайте оплаты нет. За платный продукт вы платите прямо в магазине при получении (наличными или способом, который принимает магазин). Бесплатные продукты — бесплатно.",
     "There's no payment on the site. You pay for paid products directly at the store on pick-up (cash or whatever the store accepts). Free products are free."),
    ("Срок годности и условия хранения указывает сам магазин — они есть в карточке продукта. При получении обязательно проверьте состояние и срок сами. "
     "Просроченные предложения скрываются с сайта автоматически.",
     "The store sets the expiry date and storage conditions — they're on the product card. Always check the condition and date yourself on pick-up. "
     "Expired offers are hidden from the site automatically."),
    ("В целях безопасности публиковать сырое мясо и рыбу запрещено. Разрешены хлеб и выпечка, овощи и фрукты, молочные продукты, готовая еда, крупы и напитки.",
     "For safety, raw meat and fish can't be published. Bread and bakery, fruit and vegetables, dairy, ready meals, grains and drinks are allowed."),
    ("Благотворительные фонды регистрируются с ролью «Благотворительность». Им предлагаются бесплатные продукты, о новых предложениях приходят уведомления. "
     "Магазины видят фонды первыми в списке «Получатели рядом».",
     "Charities sign up with the “Charity” role. They're offered free products and get notified about new offers. "
     "Stores see charities first in the “Nearby recipients” list."),
    ("Как магазин, откройте раздел «Новое предложение». Загрузите фото или напишите одно предложение, например: «20 шт хлеба, 150 ₸ вместо 300 ₸, до 21:00» — "
     "AI сам заполнит форму. Срок годности и условия хранения укажите сами и нажмите «Опубликовать».",
     "As a store, open “New offer”. Upload a photo or write one sentence, e.g. “20 loaves, 150 ₸ instead of 300 ₸, until 21:00” — "
     "the AI fills in the form. Enter the expiry date and storage yourself, then press “Publish”."),
    ("Когда приходит бронь, в разделе «Мои предложения» видно, кто забронировал. Когда покупатель заберёт продукт, нажмите «Выдано» — статистика обновится.",
     "When a booking arrives, “My offers” shows who booked. Once the buyer picks it up, press “Handed over” — the statistics update."),
    ("Уведомления — в разделе «Уведомления». Они приходят, когда рядом появляется новый продукт, когда бронь подтверждена или отменена.",
     "Notifications are in the Notifications section. You get them when a new product appears nearby and when a booking is confirmed or cancelled."),
    ("В разделе «Статистика» — вес спасённой еды (кг), число выданных предложений и диаграмма по категориям.",
     "Statistics shows the weight of food saved (kg), the number of offers handed over and a chart by category."),
    ("В разделе «Продукты» слева есть фильтры: расстояние (1–10 км), цена (только бесплатные, от/до), категория, тип магазина и конкретный магазин. "
     "Сверху — сортировка: ближайшие, дешевле, большая скидка, скоро закончится, новые.",
     "Products has filters on the left: distance (1–10 km), price (free only, from/to), category, store type and a specific store. "
     "Sorting is at the top: nearest, cheapest, biggest discount, ending soon, newest."),
    ("Телефон каждого магазина есть в разделе «Магазины» и после брони — в «Мои брони». Вопросы по сайту можно писать в этот чат.",
     "Each store's phone is in Stores and, after booking, in “My bookings”. Ask questions about the site in this chat."),
]

RECIPES_TR = [
    ("Салат из помидоров и огурцов", "Нарежьте помидоры и огурцы, добавьте соль, масло или сметану. Готово за 5 минут.",
     "Tomato and cucumber salad", "Chop tomatoes and cucumbers, add salt and oil or sour cream. Ready in 5 minutes."),
    ("Печёные яблоки", "Удалите сердцевину, положите мёд или сахар с корицей и запекайте 20–25 минут при 180°C.",
     "Baked apples", "Core the apples, fill with honey or sugar and cinnamon, bake 20–25 minutes at 180°C."),
    ("Банановый смузи", "Смешайте банан с йогуртом (или молоком/айраном) в блендере. Переспелый банан даже слаще.",
     "Banana smoothie", "Blend a banana with yoghurt (or milk/ayran). Over-ripe bananas are even sweeter."),
    ("Картофельное пюре", "Отварите картофель, добавьте горячее молоко и масло, разомните. Посолите по вкусу.",
     "Mashed potatoes", "Boil the potatoes, add hot milk and butter and mash. Salt to taste."),
    ("Гречка с молоком", "Сварите гречку на воде и залейте тёплым молоком. Отличный завтрак.",
     "Buckwheat with milk", "Cook buckwheat in water and pour warm milk over it. A great breakfast."),
    ("Тосты из хлеба", "Нарежьте вчерашний хлеб, подрумяньте на сковороде или в духовке, намажьте творогом или сметаной. Старый хлеб не пропадёт.",
     "Bread toasts", "Slice yesterday's bread, toast it in a pan or oven and top with cottage cheese or sour cream. No bread goes to waste."),
    ("Завтрак из творога и сметаны", "Добавьте к домашнему творогу сметану, фрукты или мёд.",
     "Cottage cheese breakfast", "Add sour cream, fruit or honey to homemade cottage cheese."),
]

LANG_NAME = {"kk": "Kazakh", "ru": "Russian", "en": "English"}
