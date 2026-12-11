# CLAUDE.md — Pension Fund Evaluator (PFE)

Веб-приложение для вкладчика ЕНПФ: сравнение пенсионного портфеля **НБ РК (ENPF/NBK, бенчмарк)** с частными **УИП** (IPM) и расчёт перевода/распределения накоплений между ними. Учебный проект QIM (GA1 — продукт, GA2 — Rule Lab). Офлайн: работает только на снимке данных `data/raw/`.

## 1. Стек и архитектура

- **Backend:** Python ≥3.10 (venv в `.venv/`), pandas/numpy, FastAPI + uvicorn, pydantic v2, PyYAML. Пакет `pfe` в `src/` (`pip install -e .`).
- **Frontend:** React 18 + TypeScript 5.6 + Vite 6 + Tailwind 4 + Recharts. Собранный `frontend/dist/` коммитится — для запуска Node.js не нужен.
- **Поток данных:** `data/raw/` → `pfe.data` (парсинг, валидация) → `pfe.core` (все формулы, чистые функции) → `app.py` (JSON, без вычислений) → `frontend/` (только рендер и форматирование).

| Слой | Где | Что |
|---|---|---|
| Настройки | `src/pfe/config.py` | Пути, ID ЕНПФ API, окна (1Y/3Y/5Y/MAX, дефолт 5Y), bootstrap, forecast, Rule Lab, `RISK_LEVELS`, `MIX_EXAMPLE` |
| Реестр УИП | `config/ipm_registry.yaml` | **Единственный** источник списка УИП: `data_key`, цвета (light/dark), `transfer_status`, `age_limits`, логотипы, `verified` |
| Правовые факты | `config/pension_rules.yaml` | Факты с `source`/`as_of`/`applied`/`verified`; факт без записи здесь не применяется |
| Классы активов | `config/composition_classes.json` | 21 категория ЕНПФ → 7 классов; неизвестная категория = ошибка загрузки |
| Данные | `src/pfe/data/enpf.py` | Чтение снимка, `build_monthly_dataset()`, `drop_placeholder`, CPI, базовая ставка; `refresh_raw_data()` — единственный сетевой код |
| | `data/registry.py`, `validate.py`, `cards.py`, `trials.py`, `rulelab.py` | Загрузка/валидация YAML; проверки рядов; RULE/RESULT cards; журнал `trials.csv`; payload Rule Lab |
| Формулы | `src/pfe/core/metrics.py` | Все GA1-формулы (доходность, риск, Sharpe, M², бета, VaR…) |
| | `core/eligibility.py` | Доступность перевода в УИП (возраст/пол/дата/статус) |
| | `core/mix.py` | Распределение накоплений НБ РК + несколько УИП |
| | `core/inference.py` | Block bootstrap, интервалы M²/Sharpe, Holm, E7, break-even |
| | `core/strategy.py` | **Стратегия B1** (главная): Ledoit–Wolf, реальная средняя, min-variance с ограничениями, бэктест с годовым пересмотром |
| | `core/forecast.py` | Monte Carlo сценарий до пенсии (вне меню, F5) |
| | `core/evidence.py`, `rule.py`, `backtest.py` | GA2: E1–E8 для B1 (`strategy_evidence`), контракт правила; старый in/out-движок |
| | `core/views.py` | Сборка всех JSON-ответов экранов, общее окно |
| | `core/drill.py`, `data/csv_loader.py` | Final F5: замороженное B1 на незнакомом CSV (относительные окна, DATA_MISSING, журнал проблем данных) |
| | `core/ledger.py` | Строка forward ledger (signal / position) |
| | `core/profile.py` | Personalized Strategy (`objective: "personal"`): HCR, RC, RT, c(H), s, σ_target, recovery, таблица решений (DECISIONS #58–#59, METHODS §P) |
| API | `app.py` | FastAPI-эндпоинты + раздача SPA из `frontend/dist/` |
| UI | `frontend/src/` | `api.ts` (TS-типы ответов + клиент), `state.tsx` (общий выбор), `entities.tsx` (реестр, picker, eligibility), `format.ts` (только форматирование), `i18n.tsx` (EN/RU/KZ), `pages/*.tsx`, `components/ui.tsx` |
| Тесты | `tests/` | Known-answer на синтетике (`synthetic_data.py`), API, eligibility, mix, снапшот, canary |
| Скрипты | `scripts/` | `fetch_data.py`, `make_evidence.py`, `make_annex.py`, `probe_enpf_ids.py`, `run_drill.py`, `forward_ledger.py`, `bootstrap_sensitivity.py` |
| Док-ты | `docs/METHODS.md`, `DECISIONS.md`, `DATA.md` | Формулы; журнал решений (#1–#64); источники данных; `ASSUMPTIONS.md` (допущения), `LIMITATIONS.md` (ограничения) |

### API (`app.py`)
| Метод | Путь | Ядро |
|---|---|---|
| GET | `/api/strategy?age&sex&amount` | `views.strategy_today` + `views.strategy_backtest` (через `data.rulelab.strategy_pack`) |
| GET | `/api/meta` | реестр, окна, источники, `transfer_rule` |
| GET | `/api/eligibility?age&sex&on_date` | `eligibility.eligibility_all` |
| GET | `/api/overview?manager&keys&window&mode&amount` | `views.overview` (M² + Holm, графики, specialists) |
| GET | `/api/risk`, `/api/split`, `/api/composition` | `views.risk` / `views.split` / `views.composition` |
| POST | `/api/mix` (`MixIn`) | `views.mix`; `MixError` → **422** `{code, message}` |
| POST | `/api/forecast` (`ForecastIn`) | `views.forecast` |
| GET | `/api/rulelab`, `/api/trials` | `build_rule_lab()` (то же, что пишет `evidence/`) |
| POST | `/api/advisor` (`AdvisorInputs`) | `advisor.calculate`; `objective: "personal"` → `profile.personal` (подраздел «Моя стратегия» страницы `#/strategy`) |

Ответы кэшируются `lru_cache` по сигнатуре снимка (`enpf.snapshot_signature()`). `keys` — отмеченные фонды через запятую; `manager` обязан входить в `keys`.

## 2. Бизнес-правила

### Доступность перевода в УИП (`core/eligibility.py`)
Порядок проверки (первое совпадение):
1. НБ РК (`always_available`) → всегда `available`.
2. `closed_to_new_transfers` и дата ≥ `status_since` → закрыт (сейчас **Halyk Global Markets** с 2026-01-01).
3. `age_limits` задан: возраст ≥ лимита пола → `unavailable_age` (**Alatau City Invest, Tansar Capital: муж. < 60, жен. < 58**; лимит exclusive).
4. Пол не указан и `min ≤ age < max` → `depends_on_sex` (пол никогда не угадывается).
5. Лимит есть, возраст не введён → `age_unknown`; `age_limits: TODO` → `unknown_restriction`.
6. Нет ряда доходности → `no_data`; иначе `available`.
- `LOCKED = {unavailable_age, closed_to_new_transfers, no_data}` — не могут получить вес в миксе.
- **Порога минимальной достаточности нет** (факт `transfer_up_to_100pct`, с 2026-09-07 до 100% ОПВ). Есть тест, запрещающий его возврат.
- Пол/возраст не хранятся (только сессия UI).

### Распределение (mix, `core/mix.py`) — ГИПОТЕТИЧЕСКАЯ историческая симуляция
- Ввод: % на каждый УИП → `from_percent` (/100). Проверки: `w ≥ 0`, `Σw ≤ 1` (TOL 1e-9), нет веса у locked. НБ РК получает `1 − Σw`. **Автонормализации нет.**
- Buy-and-hold от начала окна (дефолт): `Wᵢ(t) = wᵢ·Π(1+rᵢ)`, `r_mix = W(t)/W(t−1) − 1`. Annual rebalance — только в ядре (каждые 12 мес.), в UI не выведен. Помесячной ребалансировки нет (факт `one_year_before_next_change`).
- Диверсификация = `Σwᵢσᵢ − σ_mix` (годовые, стартовые веса); «значима» при > 0.0005.
- Вклад части в ₸ = `amount·(Wᵢ(T) − wᵢ)`; сумма = общий прирост.
- Пресеты: всё в НБ РК, равные доли доступных, `MIX_EXAMPLE` (40% BCC, 30% Alatau) — если все доступны.

### Общее окно (`views.common_window`)
Месяцы = НБ РК ∩ базовая ставка ∩ CPI ∩ каждый отмеченный фонд; конец = последний общий месяц; старт = `max(первый, конец − пресет + 1)`. `limited_by` — фонд, сдвинувший старт. Окна никогда не смешиваются.

### Формулы (`core/metrics.py`, подробно — `docs/METHODS.md`)
Все величины — месячные десятичные доли (0.01 = 1%).
- `r_t = UV_t/UV_{t−1} − 1` (UV на 1-е число M+1 = конец M). Реальная: `(1+r)/(1+π) − 1` (точная, не `r − π`), `π = CPI/100 − 1`.
- rf = **базовая ставка НБ РК** (среднее по дням месяца), месячная `(1+y)^(1/12) − 1` (не `y/12`). Депозиты нигде не используются (F1).
- CAGR геометрический `(1+cum)^(12/n) − 1`; SD с `ddof=1`; волатильность `×√12`.
- Sharpe = `mean(r−rf)/SD(r−rf)·√12`; SE (Lo) `√12·√((1+SR_m²/2)/n)`.
- **M² vs НБ РК (headline)** = `Sharpe_УИП·σ(excess НБ РК) + 12·mean(rf) − 12·mean(r_НБ)`; M²(НБ РК) = 0.
- Интервалы: парный circular block bootstrap, блок 6 мес., 2000 draws, seed 20261118, 90%; p = `2·min(P≤0, P≥0)`; Holm по отмеченным УИП, «не случайно» при p_Holm < 0.10.
- Drawdown от `max(W, старт)`; recovery `L/(1−L)`; VaR/CVaR 5% исторические; risk level: < 4% Low, 4–8% Moderate, ≥ 8% Elevated.
- Бета/альфа — регрессия excess УИП на excess НБ РК, 95% CI (1.96·SE).

### Прогноз (`core/forecast.py`) — СЦЕНАРИЙ
10 000 путей, seed 20261118, совместный 12-мес. block bootstrap (УИП, НБ РК, CPI). Доля `share` текущего баланса → УИП, остальное → НБ РК. Взносы = зарплата × 10% ОПВ, постоянны в реальном выражении, **зачисляются в НБ РК**. Выход: P5/P25/P50/P75/P95 по годам, номинал и реал. Ограничения: возраст 18–69, пенсия ≤ 70.

### Данные
- `drop_placeholder`: стартовое значение 100 до первого перевода удаляется (скачок > 2×).
- Валидация (`validate.py`): диапазоны UV/CPI, пропуски ≤ 10 дней, ревизии ≤ 0.01%.
- Tansar: история с 04.2026, состав портфеля не собирается (`COMPOSITION_NOT_COLLECTED`).

### Стратегия B1 (главная вкладка, RULE_CARD.md, docs/brief/B1 — Rule Card)
- Вопрос: как распределить накопления между НБ РК и УИП, чтобы минимизировать волатильность и не отстать от инфляции в рамках закона.
- Решение раз в год (с 2023-03) по 24 мес.: Σ = Ledoit–Wolf (constant correlation) номинальных доходностей; μ = средняя реальная доходность; `min wᵀΣw`, Σw=1, w≥0, μᵀw≥0; нет решения → **Do Nothing**. Веса с t+1, между пересмотрами дрейфуют. Turnover one-way ½Σ|Δw|, издержки 0 / 0,1 / 0,5%.
- Вселенная: реестр минус `closed_to_new_transfers` (HGM); фонд — только при ≥ 24 мес. истории; для вкладчика — ещё и возрастные лимиты.
- Бенчмарки: 100% НБ РК, равные доли, GMV. Headline (Product Card) — годовая волатильность; R8: vol < vol НБ РК и real CAGR ≥ 0.
- Окна: warm-up 2021-04–2023-03, train 2023-04–2024-03, validation 2024-04–2025-03, test 2025-04–2026-08 **открыт один раз 2026-12-11** (`config.TEST_OPENED`, DECISIONS #57); повторное открытие — только с записью в DECISIONS и учётом.
- Заморожено 2026-12-11 (DECISIONS #55, тег `freeze-w13`): execution delay = 0, ребалансировка при любом изменении целевых весов. Любое изменение правила после freeze — запись в DECISIONS и trial.
- RED-пункты: R3–R5 и R8 написаны командой; toy example (`docs/TOY_EXAMPLE.md`), объяснение canary (`docs/CANARY.md`), вердикт и limits написаны Claude Code с разрешения преподавателя (2026-12-11, отмечено в AI_USE.md) — команда должна уметь объяснить их устно.

### Advisor (подраздел «Сравнить самому» страницы «Стратегия», `core/advisor.py`) — `RULE_CARD_ADVISOR.md` (B1 — Updated Rule Card)
- `RULE_CARD.md` — исходное исследовательское правило B1 (Rule Lab); `RULE_CARD_ADVISOR.md` — правило калькулятора Advisor (DECISIONS #46).
- Доля НБ РК фиксирована, остаток — сетка 5 п.п. по УИП; Σ̂ = Ledoit–Wolf (`strategy.ledoit_wolf_cc`), μ_real = `strategy.real_mean` за 24 мес.; фильтр wᵀμ_real ≥ 0 для всех 5 целей; нет допустимой точки → INFEASIBLE / Do Nothing; сравнения: 100% НБ РК и та же цель без фильтра; валютный стресс — 5-й перцентиль месячных USD/KZT 2021-04–2026-08.
- Открыто (не назначать): правило при равенстве (сейчас первая точка сетки), execution delay, порог ребалансировки, сценарная доходность для расчёта взносов.
- Состав фондов = список карточки (`advisor.FUNDS`, R2/R7), сверяется с реестром (`outside_universe`); расчёт стартует с текущего месяца и подписан как сценарий; цель по умолчанию — минимум колебаний (DECISIONS #48).
- `scripts/make_evidence.py` **дописывает строки в trials.csv при каждом запуске** — запускать только при изменении данных/правила; `--no-trials` пересобирает файлы без записи.

### Personalized Strategy (`#/strategy`, подраздел «Моя стратегия»; `core/profile.py`) — DECISIONS #58–#60, METHODS §P
- Страница «Стратегия» — один пункт меню, три подраздела: «Моя стратегия» (по умолчанию, `#/strategy`), «Сравнить самому» (Advisor, 5 целей, `#/strategy/compare`), «Правило B1» (`#/strategy/b1`). Старая ссылка `#/personal` ведёт на `#/strategy` (DECISIONS #60).
- Очередь 1 ТЗ `docs/brief/PFE_TZ_Personalized_Strategy.md`: шестой режим Advisor; параметры — `config/advisor_demo.json` → `personal` (допущения модели). Оценки, сетка, стрессы — из `advisor.py`; B1 и пять целей не меняются.
- s = min(RC, RT, c(H)); σ_target на базовой сетке (лимит 40% на частного УИП); фильтры: реальная доходность (если ≥ 13 мес. до пенсии), L, recovery; выбор — max wᵀμ, tie-break σ → стресс → HHI → первая точка; INFEASIBLE → Do Nothing, риск не повышается.
- Профиль клиента (возраст, пол, накопления, ОПВ/зарплата, работа) общий со вкладкой «Стратегия» (`state.tsx`, только сессия).
- На текущих данных 100% НБК не проходит фильтр инфляции → правила KEEP_ENPF не срабатывают, все контрольные клиенты — TRANSFER_CAUTION (#59, записано в тестах).

## 3. Команды

```powershell
# backend (из корня PENSION-FUND-)
python -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements.txt
python app.py                        # http://127.0.0.1:8000 (--no-browser, --port N)
pytest -v                            # все тесты (сейчас: 289 passed, 0 skipped)

# frontend
cd frontend; npm install
npm run dev                          # Vite, проксирует /api на :8000 (нужен запущенный app.py)
npm run typecheck                    # tsc -b
npm run build                        # → frontend/dist/ (коммитить вместе с изменениями UI)

# данные (только по явной просьбе — сеть, перезаписывает снимок)
python scripts/fetch_data.py [--check]
python scripts/make_evidence.py      # после обновления данных; коммитить data/raw + evidence вместе

# Final
python scripts/run_drill.py NEW.csv --with-tests   # drill; пишет trials_drill.csv (--no-trials для репетиций)
python scripts/forward_ledger.py     # dry run; --append пишет forward_ledger.csv (первую строку — только команда при freeze)
python scripts/bootstrap_sensitivity.py   # annex/bootstrap_sensitivity.csv
python scripts/personal_sensitivity.py    # annex/personal_sensitivity.csv (T-15, Personalized Strategy)
python scripts/dossier_numbers.py --write  # числа DOSSIER.md и RESULT_CARD.md из evidence/ (тест проверяет)
python scripts/export_dossier.py     # docs/dossier/DOSSIER.pdf
```

## 4. Правила разработки

**Точность финансовых расчётов**
- Все формулы — только в `src/pfe/core/` как чистые функции. **В `app.py` и во фронтенде арифметики над деньгами/доходностями нет.** `format.ts` только форматирует.
- Не менять конвенции: десятичные доли, `ddof=1`, `√12`, геометрический CAGR, точная реальная доходность, `(1+y)^(1/12)`, rf = базовая ставка НБ РК.
- Не округлять в ядре (кроме `mix.to_percent` для отображения). Округление — только в `format.ts`.
- Детерминизм: фиксированные seeds из `config.py`; не менять без записи в `DECISIONS.md`.
- NaN/inf → `None` через `evidence.finite()` перед отдачей в JSON.
- Любое изменение формулы: обновить `docs/METHODS.md`, добавить/обновить known-answer тест, при смене решения — строка в `DECISIONS.md`.
- Не хардкодить УИП, лимиты, статусы, правовые факты — только `ipm_registry.yaml` / `pension_rules.yaml`. `verified: true` ставит только команда.
- Raw-файлы в `data/raw/` не править руками и не переименовывать. Приложение не ходит в сеть.

**Консистентность типов backend ↔ frontend**
- Ответы — свободные `dict` из `views.py` (response-моделей нет), запросы — pydantic `MixIn`/`ForecastIn`. TS-типы в `frontend/src/api.ts` поддерживаются **вручную**.
- При изменении ключа/типа в ответе ядра или в pydantic-модели: в том же изменении обновить `api.ts` (тип + клиент), затронутые страницы, `tests/test_api.py`; затем `npm run typecheck` и `pytest`.
- Перечисления синхронны: `eligibility.STATUSES` ↔ `Status`, `registry.TRANSFER_STATUSES` ↔ `Entity.transfer_status`, `MixError.code` ↔ обработка `Refused`, `rebalance: none|annual`.
- Ключи фондов — `data_key` (NBRK, BCC, ALATAU, CENTRAS, HF, HGM, TANSAR); веса в API — в %, в ядре — доли.
- Новые тексты UI — во все три языка `i18n.tsx` (язык по умолчанию EN; тексты пошагового пути — раздел `ux`).

**UI: постепенное раскрытие**
- Дизайн — `docs/DESIGN_SPEC.md` и макеты `docs/*.dc.html` (DECISIONS #65): меню Моя стратегия · Выбрать самому · Сравнение · Риск · Фонды, главная `#/home`; «Моя стратегия» — опрос по одному вопросу и результат; главный вывод — тёмно-синяя карточка (`ResultHero`/`AccentCard`), главная кнопка — салатовая (`btn.cta`); предупреждение `Disclaimer` на главной, результате и в «Выбрать самому»; фонды с долей 0% не показываются (только фильтр отображения); подписи «слабо/умеренно/заметнее» — `format.swingLevel`. Графики — `components/chart.tsx` (тёмная панель, `PillTip`).
- Всё для специалистов (CAGR, M², Sharpe, VaR, перцентили, окна, таблицы, допущения) — только внутри `Advanced` («More details»). Новые метрики не выносить на первый экран.
- Термины поясняются через `HelpTip` («?», открывается наведением, фокусом с клавиатуры и нажатием). Палитру и стиль менять только вместе с `docs/DESIGN_SPEC.md` и записью в DECISIONS.

## 5. Известные расхождения / TODO
- Все правовые факты и большинство записей реестра `verified: false`; файлы-источники (`data/raw/registry/`, `data/raw/legal/`) отсутствуют.
- `fee_by_period` в реестре не используется (смысл колонки не подтверждён).
- B1 и Product Card называют безрисковой ставкой депозит — в коде базовая ставка (F1, DECISIONS #37); команде поправить документы.
- На train+validation B1 = Do Nothing (все реальные средние < 0 в окнах с 2022 г.) — объяснить на защите.
- Git: remote `ggg` (Pension-Fund-Evaluator-GGG-), рабочая ветка `ga2`; версия Advisor 2.0 из архива автора — ветка `advisor-2.0` (текущая; Final-работы — поверх неё).
- Final: тег `freeze-w13` на c7b97ae (локально), тест открыт один раз 2026-12-11 (DECISIONS #57; второй раз — только с записью и учётом), forward ledger начат (дописывать `forward_ledger.py --append` после каждого обновления данных). Drill с бенчмарком «кэш» вырождается в 100% кэш (DECISIONS #50).
