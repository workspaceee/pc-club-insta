# plan.md — AI-администратор компьютерного клуба (Instagram + Claude + Telegram)

## 1) Objectives
- Доказать работоспособность **ядра**: webhook Instagram → дедуп → обработка AI (структурированный JSON) → проверка правил/доступности → ответ/эскалация в Telegram.
- Построить **V1 админ-панель** в стиле Corbel: управление бизнес-данными, знаниями, тарифами, категориями/ёмкостью, правилами риска, интеграциями, диалогами и бронями.
- Заложить архитектуру для будущего переезда на **PostgreSQL/Redis/Celery/Docker Compose** (слои repository/service, абстракция очереди, миграционный README), сохранив текущий стек платформы (FastAPI+React+MongoDB).
- Сделать LLM-интеграцию **конфигурируемой** (провайдер/ключ/модель в панели): сейчас Emergent key + Claude, позже OpenRouter.

## 2) Implementation Steps

### Phase 1 — Core POC (изоляция, пока не заработает) — Status: COMPLETED (13/13 checks pass)
**User stories (POC)**
1. Как разработчик, я хочу отправить тестовый webhook payload и увидеть, что сообщение сохранено один раз (дедуп по mid).
2. Как система, я хочу получать от LLM строго JSON по контракту, чтобы backend мог валидировать действия.
3. Как администратор, я хочу проверить расчёт доступности по пересечению интервалов и ёмкости категорий.
4. Как система, я хочу атомарно создавать бронь так, чтобы два параллельных запроса не превысили ёмкость.
5. Как менеджер, я хочу получить Telegram-уведомление при эскалации с причиной и собранными параметрами.

**Steps**
1. **Research / playbooks checkpoint** (быстро): сверить интеграционный плейбук Instagram Messaging (Instagram Login) и emergentintegrations LLM; зафиксировать версии/эндпоинты/ограничения окна.
2. **POC scripts (pytest/standalone):**
   - `poc_webhook_signature_and_dedupe.py`: HMAC SHA256 проверка `X-Hub-Signature-256` (App Secret), сохранение в Mongo с уникальностью `mid`.
   - `poc_llm_structured_json.py`: вызов Claude через `emergentintegrations.LlmChat` с системным промптом и строгой JSON-схемой; валидация через Pydantic.
   - `poc_rag_retrieval.py`: простая RAG-выборка из `KnowledgeItem` (MVP: keyword/BM25-like + ограничение topK), сбор контекста.
   - `poc_booking_atomic.py`: проверка пересечений и атомарная запись брони (транзакция Mongo / уникальный guard-документ на слот/категорию/интервал или сериализация через optimistic lock).
   - `poc_telegram_notify.py`: отправка тестового уведомления и шаблонизация.
3. **Core orchestrator POC:** функция `process_incoming_message(conversation_id, message)`:
   - загрузка настроек/статуса диалога (AUTO vs WAITING_HUMAN/HUMAN_ACTIVE)
   - извлечение intent/extracted/action из LLM
   - backend-валидации (обязательные поля, лимиты, confidence threshold, наличие источника)
   - выполнение разрешённого действия (reply/clarify/check/create/handoff)
4. **Fix-until-works:** добиться стабильного прохождения POC тестов (повторы webhook, параллельные брони, неверный JSON от LLM → безопасный handoff).

### Phase 2 — V1 App Development (MVP вокруг доказанного ядра; без сложностей сверх ТЗ) — Status: COMPLETED (testing iteration 1: backend 97%, frontend ~92%; all reported issues fixed)
**User stories (V1)**
1. Как владелец клуба, я хочу заполнить профиль бизнеса (адрес, часы, контакты), чтобы AI отвечал только подтверждёнными данными.
2. Как владелец, я хочу настроить категории ресурсов и их ёмкость, чтобы бронирования считались корректно.
3. Как администратор, я хочу видеть диалоги и причины эскалации, чтобы быстро забрать разговор.
4. Как администратор, я хочу нажать “Возобновить AI” после ручной работы, чтобы автоответы снова включились.
5. Как администратор, я хочу подключить Telegram и проверить тестовое сообщение, чтобы уведомления гарантированно доходили.

**Backend (FastAPI + Mongo)**
1. **Проектная структура (монолит, но слоями):** `api/`, `services/`, `repos/`, `models/`, `integrations/` (instagram/telegram/llm), `tasks/` (пока inline/async, с интерфейсом под будущий Celery).
2. **Схемы Mongo + индексы:** BusinessProfile, KnowledgeItem, AISettings, RiskRules+ReplyTemplates, ResourceCategory, Tariff/Service, Customer/Conversation/Message, Reservation, Integration (encrypted), AuditEvent.
3. **Интеграции (реальные, но подключаемые позже):**
   - Instagram: endpoints `/api/instagram/webhook` (verify GET + POST signature), `/api/instagram/oauth/start|callback`, `/api/instagram/send` (для ответа), фича-флаг “не настроено” до ввода кредов.
   - Telegram: `/api/telegram/test`, отправка handoff-уведомлений.
4. **LLM service abstraction:**
   - Provider `emergent` (использует `EMERGENT_LLM_KEY`) + model `anthropic/claude-sonnet-5-5` (или выбранная в панели).
   - Provider `openrouter` (позже): OpenAI-compatible клиент через `openai`/`litellm`, ключ хранится зашифрованным.
   - В панели: выбор provider/model, сохранение ключа (маскировано; не возвращать в UI).
5. **RAG MVP:** хранение KnowledgeItem + поле `text`; retrieval (без отдельной vector DB) + topK chunks в prompt.
6. **Bookings MVP:** endpoints проверки доступности и создания/отмены; строгая атомарность; статусы.
7. **Conversation state machine:** AUTO → WAITING_HUMAN/HUMAN_ACTIVE; блок автоответов; ручное resume.
8. **Test chat simulator:** API для имитации входящих DM (создаёт Message как будто из webhook) и просмотра ответа (ускоряет разработку до готовности Meta).

**Frontend (React + TypeScript, Corbel-style)**
1. **Design system adoption:** вынести Corbel tokens/STYLE в `styles/corbel.css` (или injected style) + компоненты (Pane, Tile, DockNav, TopBar) в духе `design.txt`.
2. **Инфо-архитектура панели (разделы из ТЗ):** Бизнес, AI, База знаний, Ответы/сценарии, Тарифы, Бронирование, Риски/передача, Instagram, Telegram, Диалоги.
3. **Диалоги:** список, просмотр треда, статус, причина handoff, кнопка “Возобновить AI”, заметки менеджера.
4. **Бронирования:** таблица + простая временная шкала (MVP) + создание/отмена.
5. **Интеграции:** формы ввода/обновления секретов (без отображения полного значения), кнопки “Проверить”.

**Auth (после базового UI-скелета, чтобы не тормозить проверку ядра):**
- Подключить Clerk email+password; первый зарегистрировавшийся становится admin, остальные — pending/approve (простая модель ролей: admin/member + approval).

**End-to-end testing (1 раунд):** прогон сценариев через simulator: FAQ вопрос → ответ; бронь с уточнениями; недоступно → альтернатива; complaint/human-request → handoff + Telegram; режим manual blocks.

### Phase 3 — Hardening, QA, and “готово к Meta”
**User stories (QA)**
1. Как админ, я хочу быть уверен, что повторный webhook не создаёт повторных ответов/броней.
2. Как админ, я хочу видеть аудит изменений настроек, чтобы понимать что поменялось.
3. Как админ, я хочу безопасное хранение токенов (не видно в UI/логах), чтобы не утекли ключи.
4. Как менеджер, я хочу получать понятные уведомления Telegram со всеми собранными данными.
5. Как владелец, я хочу проверить ограничения окна сообщений и получить понятную ошибку/эскалацию при невозможности ответить.

**Steps**
1. Укрепить идемпотентность: ключи дедуп для inbound/outbound, журнал отправок.
2. Улучшить booking-атомарность и конкурентные тесты (параллельные запросы).
3. Расширить обработку типов сообщений (без текста/attachments) → безопасный handoff/шаблон.
4. Полировка UX Corbel: русификация, пустые состояния, тосты, ошибки, загрузки.
5. Подготовить чек-лист Meta: необходимые поля/скоупы/redirects; UI для подключения аккаунта; статусы соединения.

### Phase 4 — Post-V1 (по готовности внешних доступов)
**User stories (дальше)**
1. Как владелец, я хочу подключить реальный Instagram аккаунт и увидеть входящие DM в панели.
2. Как владелец, я хочу переключить LLM на OpenRouter, выбрав модель и ключ в панели.
3. Как владелец, я хочу развернуть на VPS со стеком из ТЗ (Postgres/Redis/Celery), не переписывая бизнес-логику.
4. Как админ, я хочу план обновления long-lived токена Instagram, чтобы интеграция не отваливалась.
5. Как админ, я хочу миграцию данных Mongo → Postgres (минимально: профили/диалоги/брони/настройки).

**Steps**
1. Подключение Meta OAuth + webhook на реальных кредах, тест Requests и 24h окно.
2. OpenRouter провайдер (ключ/модель в панели), A/B smoke tests.
3. Подготовка репозитория к миграции: интерфейсы repos/queue, docker-compose template, .env.example, README “VPS run”.

## 3) Next Actions (сразу)
1. Зафиксировать начальную модель Claude для POC (предложение: `anthropic/claude-sonnet-5-5`) и сохранить в настройках по умолчанию.
2. Добавить `EMERGENT_LLM_KEY` в backend env (без вывода в логи).
3. Реализовать Phase 1 POC-скрипты + минимальные Pydantic-схемы (контракт LLM).
4. Собрать минимальный simulator endpoint + простейший UI-экран “Simulator” для быстрой проверки цикла.
5. После прохождения POC-тестов — начать Phase 2 (панель + сущности + интеграции-формы).

## 4) Success Criteria
- POC: (a) webhook signature validate + дедуп работает, (b) LLM стабильно отдаёт валидный JSON, (c) брони не превышают ёмкость при параллельных запросах, (d) handoff шлёт Telegram и блокирует автоответы.
- V1: админ-панель покрывает все разделы ТЗ (MVP), настройки меняются без правок кода, диалоги/бронь/эскалации работают через simulator.
- Безопасность: секреты интеграций зашифрованы и не возвращаются в браузер; нет утечек в логах.
- Готовность к Meta: есть экран подключения/статусы/инструкции; после ввода кредов возможен end-to-end тест DM→reply в пределах окна.
- Архитектура: слои repos/services/queue позволяют заменить Mongo/inline-tasks на Postgres/Redis/Celery с минимальными изменениями бизнес-логики.


## Progress log
- Backend: FastAPI routers for settings/AI/knowledge(RAG)/catalog/bookings/conversations/simulator/integrations/dashboard/audit/users; soft deletes for knowledge, categories, tariffs.
- Frontend: React + TypeScript, Corbel design system ported to src/styles/corbel.css; dock + top PillTabs shell; pages: Обзор, Диалоги, Тестовый чат, Брони, Настройки (Бизнес, AI, База знаний, Ответы, Тарифы, Бронирование, Риски), Интеграции (Instagram, Telegram), Журнал (События, Доступ). Clerk sign-in localized ruRU.
- Blocked on user: Meta app + IG Professional test account; Telegram bot token; OpenRouter key (optional).
- Fixes after iteration 1: AI duplicate booking on follow-up confirmation (idempotent per conversation+slot), mobile dock overflow (integrations/journal via scrollable top tabs on mobile), Instagram app data clearable, toast wording, KB toggle feedback, Thread/Shell useEffect crash (by tester).
- Iteration 2 (user feedback): AI understands colloquial/typo messages, contradictions → one clarifying question (no handoff); clarification counter resets on progress and ignores rule checks; "outside hours" → offer slot until closing; change of mind → replace previous booking (or ask replace/add); "tonight 3 am" → next date; package prices in estimate; only B/W palette with light/dark circular theme switch; compact test chat. Dev helper: backend/tests/scenario_chat.py (replays dialogues).
- Iteration 3 (02.12.2026, new chat): env restored (.env from .env.example, new APP_ENCRYPTION_KEY + WEBHOOK_CRON_SECRET, Clerk re-provisioned, ADMIN_EMAIL=admin@test.com). Scenario runs: test_core_poc 13/13, scenario_chat/late/manual pass. Cron: 401 without key, 200 with key.
  - NEW: full booking edit (PUT /api/bookings/{id}: category, seats, date/time, duration, client, note, status; no-overbooking under lease excluding itself; club-rule violations → warnings; optional client notification with templates booking_changed / booking_cancelled; audit with change list). Availability endpoint: exclude_id + estimated_total.
  - UI v2: unified compact density (38px controls), page entrance animation per route, staggered lists (capped), icons in section headers, FormSection rail layout for long settings (Бизнес, Ответы и сценарии grouped), confirm dialog instead of window.confirm, skeleton loaders, bookings page redesign (summary stats, mono heatmap with legend/club-time hour, filters, clickable rows, mobile cards, quick confirm/complete/remind/edit), fixed "Сумма" (estimated_total).

## Phase: Rules brain + currency (Status: COMPLETED — AI-dependent scenarios blocked by LLM budget)
- backend/services/ai/brain.py: pre-rules (thanks/goodbye, repeated message → manager), guards on model text (unknown prices, false "booking confirmed", foreign phones/links, loops), RULEBOOK.
- backend/services/conversations/manage.py: client cancel / move / extend / seats / category of own booking, booking info, free seats counted by system, price quotes by tariffs.
- New intents/actions in contract + prompt section 7 (offtopic, abuse, money & events handoff, honest bot, prompt-injection, side answers).
- settings "brain" (toggles + limits), page /settings/brain («Мозг»), new templates group.
- Currency: core/money.py (17 currencies + custom), business.currency_code/position/decimals, GET /api/settings/currencies, Business page section with preview, money formatted everywhere (AI, bookings, tariffs).
- tests/scenario_brain.py — all brain scenarios passed before the Emergent LLM key budget ran out.
- Iteration 4: env restored again (Clerk re-provisioned, new keys). Fix: automatic messages are now fully in the client language — services/ai/language.py detects client language on inbound and translates ai/system outbound (templates are Russian) via the same LLM; staff replies untouched. Check: tests/scenario_language.py (en/de/ru pass).
- Iteration 4b: language switch fix — Cyrillic message always switches dialogue language (short Latin like "ok"/"PS5" does not); Russian target translates model output that drifted into another language; prompt: language of the LAST client message. scenario_language.py incl. switch cases: 11/11.
- Iteration 5: Instagram via Meta "API setup with Unified login" (graph.facebook.com, config_id, FB dialog, BISU token, assigned_instagram_accounts, page-token fallback); legacy Instagram login kept; api_host stored with token; token refresh only for instagram host; panel: Config ID field, webhook events text fix.
- Iteration 6: Meta app-level webhook (messages field) auto-verified/repaired in check; rejected webhooks logged. Bookings: ДД.ММ.ГГГГ DateField, 24h TimeField (also working hours), club-today default, "Ближайшие брони" strip, after-midnight banner, heatmap now-cell outline fix.
- Iteration 7: English interface. Frontend: lib/i18n.ts tx(ru, vars) + lib/en.json (Russian source -> English), RU/EN toggle in dock + sign-in page (per device, localStorage cb-lang, reload), Clerk enUS, dates via LOCALE. Codemod scripts/i18n-codemod.js wrapped strings; scripts/extract_keys.py + translate_keys.py (LLM) build dictionaries. Backend: core/i18n.py middleware (X-Lang: en) translates system texts (errors detail everywhere; full payload on dashboard/audit/conversations/bookings/integrations/simulator/ai health) via core/i18n_en.json; club content keys untouched. NOTE: Emergent LLM key budget exhausted during this iteration -> AI replies hand over until top-up.
- 7b: brain rulebook + currency names translated (FULL_PREFIXES in core/i18n.py), club time format, seat plural. Note: translate_keys.py needs LLM balance; new strings can be added to en.json / i18n_en.json by hand.

## Iteration 8 (04.12.2026) — language bug, receipts, groups, hall planner
- Env restored again (new container): backend/.env + frontend/.env recreated, Clerk re-provisioned, IMBA data re-seeded (scripts/imba_setup.py).
- FIX language: services/ai/language.py `switch_updates` — client switches language → reply_lang reset; explicit lang_pref dropped when the client writes in a third language (neither the requested one nor the one the request was written in); neutral short messages («ок», «PS5», «+») never flip. Prompt gets a system-decided «ЯЗЫК ОТВЕТА (ОБЯЗАТЕЛЬНО)» line (language.prompt_hint). scenario lang_switch / lang_ja / lang_lt pass.
- App.tsx: AdminRoute component instead of nested A(); tsc clean.
- Receipts: confirm → client gets ONLY the picture (booking_staff_confirmed default empty = no caption); panel shows the receipt thumbnail card; dialog list shows «🧾 Чек брони». Receipt PNG palette red/white/black.
- Groups: brain.group_rule (pre-model) — «впятером», «нас 6», «5 žmonėms», birthdays/tournaments/parties → handoff (codes group/event) with templates handoff_group/handoff_event; setting brain.group_handoff(_from=5) on «Мозг» page; quantity over risk.max_quantity → handoff before asking other fields.
- Templates: booking_pending/confirmed/staff_cancelled multi-line format with {total_row}.
- NEW hall planner: GET /api/bookings/floor?at= ; components/bookings/FloorPlan.tsx on Bookings page (seat map per zone, pending = hatched, time selector), Dashboard link.
- Tests: tests/test_language_group_unit.py (51 unit tests), tests/scenario_staff_decision.py (Telegram buttons → receipt only / cancel text only / double press / conflicts, no AI needed) — ALL PASS.
- BLOCKER: Emergent LLM key budget exhausted during this iteration (AI replies → handoff until top-up).
- 8b: receipt is ALWAYS English (receipt.RECEIPT_LANG) and sent exactly once per booking, only after a staff Confirm; re-confirm after a client change keeps the same link and sends nothing new; /api/receipts/* returns 404 unless the booking is confirmed/completed (picture says CONFIRMED). scenario_staff_decision.py: 23 checks pass.
- 8c: receipt has no Cyrillic: categories.name_en (panel field «Название на чеке», IMBA: PC General / PC VIP / PlayStation 5), fallback strips Cyrillic words, guest names/address transliterated (receipt.latin). Unit tests 56 pass.
