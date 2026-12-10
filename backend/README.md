# Backend — Алуа (`feature/backend`)

Сервер, дерекқор, авторизация, брондау, геолокация. Frontend пен AI бөлімдерін бір-бірімен байланыстырады.

## Не орнату керек
- Docker Desktop (PostgreSQL + PostGIS контейнерде іске қосылады)
- Python 3.12 (Docker-сіз жергілікті тексеру үшін ғана)
- VS Code кеңейтімдері: Python, Docker

## Менің файлдарым (тек осыларды өзгертемін)
| Файл | Не істейді |
|---|---|
| `backend/Dockerfile` | Backend контейнерін құрастыру |
| `backend/requirements.txt` | Backend кітапханалары (AI кітапханалары — `ai/requirements.txt`) |
| `backend/app/__init__.py` | Python пакеті |
| `backend/app/config.py` | Орта айнымалылары (`DATABASE_URL`, `SECRET_KEY`, `ANTHROPIC_API_KEY`…) |
| `backend/app/constants.py` | Санаттар, рөлдер, өлшем бірліктері, Астана аудандары |
| `backend/app/database.py` | Async SQLAlchemy қосылымы |
| `backend/app/models.py` | Кестелер: `users`, `offers`, `claims`, `notifications` |
| `backend/app/schemas.py` | Pydantic сұрау/жауап схемалары (AI-дың `ChatIn`, `ParseOfferIn` схемалары да осында) |
| `backend/app/security.py` | bcrypt құпиясөз, JWT токен |
| `backend/app/deps.py` | `get_current_user`, `require_role` |
| `backend/app/geo.py` | PostGIS `ST_Distance` қашықтық |
| `backend/app/services.py` | `offer_out`, хабарландыру, email |
| `backend/app/main.py` | FastAPI қосымшасы, миграция, демо деректер (6 нақты дүкен, өнімдер), `ai.router` қосу |
| `backend/app/routers/__init__.py` | Пакет |
| `backend/app/routers/auth.py` | `/api/meta`, `/api/auth/register`, `/api/auth/login`, `/api/auth/me` |
| `backend/app/routers/offers.py` | Өнім жариялау, тізім + сүзгі, ұсыныстар, брондау, өшіру, сурет жүктеу |
| `backend/app/routers/claims.py` | Менің брондарым, растау, болдырмау |
| `backend/app/routers/stores.py` | `/api/stores` — дүкендер тізімі |
| `backend/app/routers/public.py` | `/api/public/summary` — басты бетке тіркелусіз статистика |
| `backend/app/routers/stats.py` | `/api/stats` — статистика |
| `backend/app/routers/notifications.py` | Хабарламалар |
| `backend/README.md` | Осы файл |

## AI бөлімімен байланыс (келісім)
Backend `ai/` папкасынан (Камила) мына функцияларды **шақырады**, бірақ ол файлдарды **өзгертпейді**:

| Қайда | Не шақырады |
|---|---|
| `routers/offers.py` → `/api/offers/analyze` | `ai.analyze_image(data, content_type, filename)` → `dict` |
| `routers/offers.py` → тізім, іздеу | `ai.keywords.search_terms(q)` → `(terms, categories)` |
| `routers/offers.py` → `/recommended` | `ai.matching.score_offer_for_user(...)` → `(score, reason)` |
| `routers/offers.py` → `/{id}/recipients` | `ai.matching.score_recipient(...)` → `(score, match)` |
| `routers/offers.py`, `main.py` | `ai.photos.stock_photo(title, category)` → URL немесе `None` |
| `main.py` | `ai.router` — `/api/ai/*` endpoint-тері |

Docker контейнерде `backend/app` → `/app/app`, `ai/` → `/app/ai` болып көшіріледі (`backend/Dockerfile`), сондықтан `import ai` жұмыс істейді.

Функцияның атауы немесе параметрлері өзгеретін болса, алдымен Камиламен келісіңіз.

## Тексеру
```bash
docker compose up --build
```
- Swagger: http://localhost:8000/docs — барлық endpoint-терді осы жерден тексеруге болады
- http://localhost:8000/api/health → `{"status":"ok"}`

> Бұл бранч жалғыз өзі толық жұмыс істемейді: `ai/` папкасы `feature/ai` бранчында. Үш бранч `main`-ге қосылғанда бәрі бірге іске қосылады.

## Қорғауда айтатын нәрселер
- JWT авторизация, үш рөл: сатып алушы/ұйым, дүкен, әкімші
- PostGIS: «жақын маңдағы» сүзгі мен алушыларды іздеу нақты метрмен есептеледі
- Брондау: бір өнімді екі адам бір уақытта брондай алмайды, мерзімі өткен ұсыныстар автоматты жабылады (`expire_loop`)
- Демо деректер: 2GIS-тегі нақты Астана дүкендері, өнімдері демо мысал
