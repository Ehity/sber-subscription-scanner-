# Сбер.Сканер Подписок

Загрузите банковскую выписку — найдём забытые подписки и посчитаем, сколько вы сможете сэкономить.

**Онлайн-демо:** https://ehity.github.io/sber-subscription-scanner-/

## Что умеет

- Разбирает выписки Сбербанка в **CSV и PDF** (кодировки utf-8/cp1251, все форматы строк)
- Находит регулярные списания и определяет **периодичность** (месячные и годовые подписки)
- Видит **смену цены** (промо → полная) и честно считает экономию за год
- Помечает **«двойные» подписки** внутри экосистемных: Кинопоиск внутри Яндекс Плюса, Звук и Okko внутри СберПрайма
- Отсекает не-подписки: переводы, ЖКХ и бюджетные платежи, розничные покупки и QR
- Даёт **прямые ссылки на отмену** и готовое заявление об отключении автопродления (для российских сервисов — со ссылками на ст. 32 ЗоЗПП и ст. 782 ГК РФ)
- **Работает без сервера**: в браузерной версии весь анализ выполняется прямо на странице, есть тестовые выписки и календарь ближайших списаний

## Новый вклад

В рамках индивидуального задания проект расширен следующим:

- результаты серверного анализа изолированы по сессии; открытый CORS убран; хранение ограничено 30 днями и 1000 сессиями;
- добавлены лимит загрузки 10 МБ и вынесение тяжёлого парсинга из event loop;
- исправлены расхождения Python/JS: склейка брендов, календарные даты и идентификаторы;
- добавлен генератор воспроизводимого HTML/JSON-отчёта по синтетической выписке;
- обновлены Vite и React-плагин, устранены уязвимости dev/tooling-зависимостей;
- добавлены Quality CI и Project CI с проверяемым артефактом.

## Как запустить

1. **Онлайн** — открыть демо по ссылке выше. Ничего устанавливать не нужно.
2. **Локально (полная версия с PDF и сохранением результатов):**
   ```
   pip install -r subscription-web/requirements.txt
   subscription-web\start_web.bat   (Windows, двойной щелчок)
   ```
   Сервер поднимется на http://127.0.0.1:8000
3. **Docker:**
   ```
   docker build -t subscanner subscription-web
   docker run -p 8000:8000 subscanner
   ```

## Сгенерировать отчёт

```bash
python -m pip install -r subscription-web/requirements.txt
python subscription-web/backend/report.py \
  --input examples/demo_statement.csv \
  --html dist/subscription-report.html \
  --json dist/subscription-report.json \
  --as-of 2026-11-26
python scripts/validate_report.py dist/subscription-report.json dist/subscription-report.html
```

Отчёт использует только синтетические данные. Дата `--as-of` фиксирует расчёт ближайших списаний и делает результат воспроизводимым.

## CI/CD

- **Quality CI** — `.github/workflows/quality.yml`: Ruff, 73 backend-теста, регрессионные проверки JS, parity Python/JS, аудит frontend-зависимостей и production-сборка.
- **Project CI** — `.github/workflows/project.yml`: запускает реальный анализ демо-выписки, проверяет HTML/JSON и выкладывает артефакт `subscription-report`.
- **Pages** — `.github/workflows/pages.yml`: отдельно публикует интерфейс на GitHub Pages.

Где посмотреть результат задания: [SUBMISSION.md](SUBMISSION.md).

## Структура репозитория

```
├─ .github/workflows/
│  ├─ quality.yml                 Quality CI: Ruff, тесты, parity, audit, сборка UI
│  ├─ project.yml                 Project CI: генерация и проверка отчёта
│  └─ pages.yml                   автопубликация сайта на GitHub Pages
├─ examples/                       фиксированные синтетические выписки
├─ scripts/                       regression, parity и validation проверки
├─ docs/analysis-rules.md         правила анализа выписки (спека)
├─ pyproject.toml                 настройки Ruff
├─ SUBMISSION.md                  результаты и ссылки для проверки задания
├─ AI_MODELS.md                   использование ИИ при разработке
└─ subscription-web/
   ├─ README.md                   подробная инструкция по запуску
   ├─ requirements.txt            библиотеки Python для сервера
   ├─ requirements-dev.txt        инструменты локальной разработки
   ├─ start_web.bat, icon.ico     запуск одной кнопкой на Windows
   ├─ Dockerfile, render.yaml     контейнер и хостинг Render
   ├─ backend/                    СЕРВЕР (Python + FastAPI)
   │  ├─ main.py                  API: приём выписки, ответы, письма
   │  ├─ analyzer.py              «мозг»: поиск подписок в выписке
   │  ├─ report.py                воспроизводимый HTML/JSON-отчёт
   │  ├─ storage.py               SQLite: отдельное состояние каждой сессии
   │  ├─ services_db.py           справочник сервисов и ссылок отмены
   │  ├─ test_generator.py        генератор тестовых выписок
   │  └─ tests/                   73 проверки (pytest)
   └─ frontend/                   ВНЕШНОСТЬ САЙТА (React + Vite + Tailwind)
      └─ src/
         ├─ App.jsx, components/  экран, карточки подписок, баннеры, график
         ├─ lib/analyzer.js       «мозг» для браузера (порт analyzer.py)
         └─ api.js                связь с сервером / автономный режим
```

Локальные проверки:

```bash
python -m pip install -r subscription-web/requirements.txt -r subscription-web/requirements-dev.txt
python -m ruff check .
python -m pytest subscription-web/backend/tests -q
node scripts/check_analyzer_regressions.mjs
python scripts/check_parity.py
cd subscription-web/frontend
npm ci
npm audit --audit-level=low
npm run build
```

Подробное описание анализа и деплоя — в [subscription-web/README.md](subscription-web/README.md).

## Лицензия

MIT — см. [LICENSE](LICENSE).
