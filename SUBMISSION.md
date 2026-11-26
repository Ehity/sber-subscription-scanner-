# Материалы для проверки индивидуального задания

## Проект

- Репозиторий: https://github.com/Ehity/sber-subscription-scanner-
- Ветка для проверки: `main`
- Назначение: поиск регулярных списаний в банковской выписке и отчёт о подписках.
- Демо: https://ehity.github.io/sber-subscription-scanner-

Статус публикации: финальная версия опубликована в `main`. Коммит исправления backend-зависимостей: [`92a4535`](https://github.com/Ehity/sber-subscription-scanner-/commit/92a4535). Успешные запуски: [Quality CI](https://github.com/Ehity/sber-subscription-scanner-/actions/runs/45882637568) и [Project CI](https://github.com/Ehity/sber-subscription-scanner-/actions/runs/45882637482).

## Новый вклад

Исходный хакатонный проект расширен, а не заменён:

1. **Изоляция пользователей.** Вместо общей строки SQLite состояние хранится в таблице `session_state` по `X-Session-ID`. Один пользователь не видит выписку другого, а сброс удаляет только текущую сессию. Записи старше 30 дней удаляются, одновременно хранится не более 1000 последних сессий.
2. **Безопасность и устойчивость API.** Удалён CORS с `allow_origins=["*"]`, добавлены валидация идентификатора сессии, лимит файла 10 МБ и предварительный лимит multipart-запроса 11 МБ. SPA fallback защищён от traversal и symlink escape. Тяжёлый разбор выполняется вне event loop.
3. **Единый анализ Python/JS.** Исправлены склейка брендов, проверка календарных дат, добавление месяцев и транслитерация идентификаторов. Длинные названия больше не схлопываются в один ID. Добавлен автоматический gate на равенство результатов двух реализаций, включая `next_charge` и `active`.
4. **Воспроизводимый отчёт.** `report.py` создаёт HTML и JSON из фиксированной синтетической выписки, фиксированной даты `as_of` и SHA-256 входа. HTML экранирует пользовательские строки и не требует внешних ресурсов.
5. **Безопасность зависимостей.** Vite обновлён до 8.4.0, React-плагин — до 6.3.0; уязвимости Vite/esbuild, `source-map-js` и `postcss-selector-parser` устранены. Quality CI запускает `npm audit --audit-level=low` до сборки.
6. **CI/CD.** Добавлены отдельные Quality CI и Project CI, а также синтетические данные, regression-проверки и валидатор артефакта.

Ключевые файлы:

- `subscription-web/backend/storage.py` — изолированное хранение;
- `subscription-web/backend/main.py` — безопасность и лимиты API;
- `subscription-web/backend/report.py` — генератор отчёта;
- `examples/demo_statement.csv` — входные данные Project CI;
- `scripts/check_parity.py` — сравнение Python и JS;
- `.github/workflows/quality.yml` — Quality CI;
- `.github/workflows/project.yml` — Project CI.

## Quality CI

Workflow: [.github/workflows/quality.yml](.github/workflows/quality.yml)

Страница запусков: https://github.com/Ehity/sber-subscription-scanner-/actions/workflows/quality.yml

Успешный запуск для `92a4535`: https://github.com/Ehity/sber-subscription-scanner-/actions/runs/45882637568 — все три job завершились со статусом `success`.

Workflow запускается на `push`, `pull_request` и вручную. Содержит три независимых job:

| Job | Проверка | Диагностика при ошибке |
|---|---|---|
| Backend tests and Ruff | Ruff и 73 backend-теста | Точное правило Ruff, файл и строка; pytest показывает имя упавшего теста |
| Python and JavaScript analyzer parity | JS regressions и сравнение двух анализаторов на одном CSV | `node:assert` для регрессий и unified diff для расхождений |
| Frontend dependency audit and production build | `npm ci`, `npm audit --audit-level=low` и `npm run build` | Таблица уязвимостей npm или ошибка установки/сборки Vite |

Функциональная проверка здесь — не формальный проход: тесты API проверяют сессионную изоляцию, сброс, лимит загрузки и deep links; parity gate требует минимум четыре найденные подписки в обеих реализациях, поэтому два пустых результата не будут приняты.

## Project CI

Workflow: [.github/workflows/project.yml](.github/workflows/project.yml)

Страница запусков: https://github.com/Ehity/sber-subscription-scanner-/actions/workflows/project.yml

Успешный запуск для `92a4535`: https://github.com/Ehity/sber-subscription-scanner-/actions/runs/45882637482 — job `Generate and validate report` завершился со статусом `success`.

Полезный сценарий:

1. workflow запускается при push в `main` или вручную;
2. устанавливаются зависимости Python 3.11;
3. `examples/demo_statement.csv` передаётся в реальный анализатор;
4. при `--as-of 2026-11-26` создаются `dist/subscription-report.html` и `dist/subscription-report.json`;
5. `scripts/validate_report.py` проверяет JSON-контракт, итоговые суммы и полное совпадение HTML с каноническим рендером этого JSON;
6. job выкладывает оба файла как артефакт `subscription-report` с хранением 14 дней.

Ожидаемый результат для зафиксированных данных:

- 26 корректных транзакций;
- 5 подписок;
- 1 895,00 ₽ в месяц;
- 22 740,00 ₽ в год;
- невалидная дата `2026-02-30` исключена;
- `YNDX_PLUS` и `YANDEX PLUS` объединены в одну подписку.

Как проверить артефакт: открыть страницу запусков Project CI, выбрать успешный run, в блоке **Artifacts** скачать `subscription-report` и открыть HTML в браузере. Рядом в архиве находится JSON с `input_sha256`, датой и машинными данными. На 2026-11-27 артефакт доступен, его размер — 3 605 байт, SHA-256 архива — `8616a500730d550da5cd0348a8e9ee3b980f9bbadba46217ea277a70382c7893`.

## Локальное воспроизведение

Из корня репозитория:

```bash
python -m pip install -r subscription-web/requirements.txt -r subscription-web/requirements-dev.txt
python -m ruff check .
python -m pytest subscription-web/backend/tests -q
node scripts/check_analyzer_regressions.mjs
python scripts/check_parity.py

python subscription-web/backend/report.py \
  --input examples/demo_statement.csv \
  --html dist/subscription-report.html \
  --json dist/subscription-report.json \
  --as-of 2026-11-26
python scripts/validate_report.py dist/subscription-report.json dist/subscription-report.html

cd subscription-web/frontend
npm ci
npm audit --audit-level=low
npm run build
```

## Фактический локальный прогон

Дата проверки: 2026-11-27.

- Ruff: `All checks passed!`;
- pytest: 73 теста; локально `72 passed, 1 skipped` (symlink требует отдельного разрешения Windows), предупреждение Starlette/anyio устранено;
- JS regressions: 5 подписок, уникальные ID, корректные даты, склейка брендов и различия длинных названий;
- parity: demo — 26 транзакций/5 подписок; календарный fixture — 19/4; сравниваются также `next_charge` и `active` при фиксированной дате;
- отчёт: 5 подписок, 1 895,00 ₽/мес, HTML побайтно соответствует каноническому рендеру JSON;
- frontend: чистый `npm ci` и production build на Vite 8.4.0 успешны;
- `npm audit --audit-level=low`: 0 уязвимостей во всём дереве зависимостей;
- `npm audit --omit=dev`: 0 уязвимостей в production-зависимостях;
- браузерный smoke test на новой сборке: генерация выписки и `POST /api/upload` вернули 200, подписки отобразились, ошибок в консоли нет;
- изоляция в браузере: первая вкладка сохранила анализ, новая получила пустой список при другой UUID-сессии.

## Безопасность данных

В репозитории используются только синтетические транзакции. API-ключи, пароли, токены, реальные банковские выписки и персональные данные не публикуются. Случайные тестовые выписки генерируются кодом, а Project CI использует фиксированный CSV без идентификаторов людей.

## Финальный checklist

- [x] Рабочий проект и описанный новый вклад.
- [x] Quality CI с содержательными проверками и диагностикой.
- [x] Project CI с реальным сценарием и проверяемым HTML/JSON-артефактом.
- [x] `README.md`, `SUBMISSION.md`, `AI_MODELS.md`.
- [x] Синтетические данные без секретов.
- [x] Локальные проверки и браузерный smoke test пройдены.
- [x] Изменения опубликованы в `main`.
- [x] Quality CI имеет успешный запуск: https://github.com/Ehity/sber-subscription-scanner-/actions/runs/45882637568
- [x] Project CI имеет успешный запуск: https://github.com/Ehity/sber-subscription-scanner-/actions/runs/45882637482
- [ ] Артефакт `subscription-report` скачан и проверен преподавателем.
