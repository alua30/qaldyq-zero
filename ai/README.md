# AI — Камила (`feature/ai`)

Сурет тану, өнім атауы мен санатын анықтау, хабарландыру мәтінін жазу, алушыларды сәйкестендіру, AI чат.

## Не орнату керек
- Docker Desktop (жобаны толық іске қосу үшін)
- Python 3.12
- Anthropic API кілті: https://console.anthropic.com → API Keys. Кілтті **тек** `.env` файлына жазыңыз: `ANTHROPIC_API_KEY=sk-ant-...`. `.env` GitHub-қа жіберілмейді (`.gitignore`).
- Кілт болмаса да бәрі жұмыс істейді — **демо режим** (кілт сөздер мен ережелер бойынша).

> Тапсырмада «OpenAI Vision немесе басқа мультимодальды модель» деп жазылған. Біз Anthropic Claude мультимодальды моделін қолданамыз — ол суретті де, мәтінді де түсінеді.

## Менің файлдарым — `ai/` папкасы (тек осыларды өзгертемін)
| Файл | Не істейді |
|---|---|
| `ai/__init__.py` | Пакет: `analyze_image`, `parse_offer_text`, `chat` функцияларын сыртқа шығарады |
| `ai/core.py` | Негізгі AI: `analyze_image` (сурет → атауы, санаты, саны, сипаттамасы), `parse_offer_text` (бір сөйлемнен форма толтыру), `chat` (AI көмекші) және олардың демо режимі |
| `ai/matching.py` | Сәйкестендіру алгоритмі: пайдаланушыға ұсыныс таңдау және өнімге ықтимал алушыларды бағалау |
| `ai/keywords.py` | Кілт сөздер мен синонимдер (kk/ru/en): «нан» → хлеб, bread, батон… |
| `ai/photos.py` | Өнім атауы бойынша сурет (Wikimedia Commons) |
| `ai/chat_i18n.py` | AI чат жауаптарын орысша/ағылшынша аудару |
| `ai/router.py` | `/api/ai/chat`, `/api/ai/parse-offer` endpoint-тері |
| `ai/requirements.txt` | AI кітапханалары (`httpx`). Жаңа кітапхана керек болса — осында қосыңыз |
| `ai/README.md` | Осы файл |

`core.py` және `router.py` backend-тің `app.config`, `app.models`, `app.schemas` т.б. модульдерін **оқиды** — оларды өзгерту керек болса, Алуаға айтыңыз.

## Негізгі функциялар (backend осыларды шақырады — атауларын өзгертпеңіз)
```python
await ai.analyze_image(data: bytes, media_type: str, filename: str) -> dict
# {"title", "category", "quantity", "unit", "description", "storage", ...}

await ai.parse_offer_text(text: str) -> dict
await ai.chat(messages, offers, user_info, lang="kk") -> {"reply": str, "offer_ids": [...]}

ai.keywords.search_terms(text) -> (terms: list[str], categories: list[str])
ai.photos.stock_photo(title, category) -> str | None

ai.matching.score_offer_for_user(category=, price=, old_price=, km=, hours_left=,
                              user_categories=, user_org_type=) -> (score, reason)
ai.matching.score_recipient(offer_category=, recipient_categories=, km=, radius_km=,
                         org_type=) -> (score, category_match)
```

## Не жақсартуға болады
- `ai/matching.py` ішіндегі салмақтар (`W_CATEGORY`, `R_DISTANCE`…) — алгоритмді өз ойыңызша баптаңыз
- `ai/keywords.py` → `CONCEPTS` — жаңа өнімдер мен синонимдер қосу
- `ai/core.py` → `CHAT_SYSTEM` — AI көмекшінің мінезі мен ережелері
- Сурет тану промпты — `ai/core.py` → `analyze_image` ішінде

## Тексеру
1. `docker compose up --build`
2. http://localhost:8000/docs → `POST /api/offers/analyze` — сурет жүктеп көріңіз (алдымен `bakery1 / demo123` болып кіріп, токен алыңыз)
3. Сайтта: «AI көмекші» бөлімінде «нан бар ма?», «500 теңгеге дейін не бар» деп сұраңыз
4. http://localhost:8000/api/health → `"ai": "live"` (кілт бар) немесе `"demo"`

## Қорғауда айтатын нәрселер
- Дүкен суретті жүктейді → AI атауын, санатын, мөлшерін, сипаттамасын өзі толтырады
- Бір сөйлеммен ұсыныс қосу: «20 нан, 150 ₸, 21:00 дейін»
- Сәйкестендіру: санат + қашықтық + уақыт + жеңілдік бойынша балл
- API кілт болмаса, демо режим: сайт ешқашан сынбайды
