# Halyk Covenant Agent v0.1.1

Первая рабочая версия собственного агента для Halyk AI Challenge.

## Что уже делает

- принимает исходный ZIP или распакованный датасет;
- читает `submission_template.json` и общий леджер;
- автоматически связывает `scenario_id` с `account_id` по `txn_id`;
- извлекает текст из всех PDF;
- находит текущий кредитный договор каждого заёмщика;
- исключает документы с пометкой «НЕДЕЙСТВУЮЩАЯ РЕДАКЦИЯ»;
- исключает черновые/промежуточные аудиторские ведомости;
- выделяет статью 6 с тремя ковенантами;
- собирает связанные документы и транзакции в сценарный пакет;
- вызывает любую OpenAI-compatible API-модель, включая совместимые Qwen endpoints;
- проверяет статусы, числа и существование `evidence_txn_id`;
- формирует JSON строго по исходному шаблону;
- на публичном наборе сравнивает результат с `ground_truth.json`.

`ground_truth.json` используется только отдельным модулем оценки после генерации. Он не передаётся модели и не участвует в решении.

## Установка на macOS

```bash
cd halyk-covenant-agent-v0.1.1
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Откройте `.env` и внесите endpoint, API-ключ, название модели, название команды и email.

## Безопасная проверка без API

```bash
python -m agent.run \
  --input /путь/к/agentic-bank-public.zip \
  --output outputs/submission.json \
  --discover-only
```

Будет создан `outputs/submission.manifest.json` с найденными договорами и документами.

## Полный запуск на публичном датасете

```bash
python -m agent.run \
  --input /путь/к/agentic-bank-public.zip \
  --output outputs/submission.json \
  --benchmark
```

## Тест одного заёмщика

```bash
python -m agent.run \
  --input /путь/к/agentic-bank-public.zip \
  --output outputs/p1.json \
  --scenario P1
```

Для конкурсного запуска не используйте `--benchmark`, поскольку в приватном наборе не будет `ground_truth.json`.

## Текущий статус

v0.1.1 — freeze-safe hotfix поверх измеренного v0.1-crashfix baseline.

Hotfix: per-covenant trace dump, deterministic operator/status override when `actual + operator + threshold` are already present, one deferred scenario retry, regression/hardcode guards, and rollback. Model/provider/submission schema/Covenant DSL/dependencies/prompts are unchanged.

Исходный baseline: воспроизводимый LLM-baseline. Следующий этап: вынести вычисления из свободного ответа модели в формальный расчётный движок, добавить повторную проверку спорных ячеек и автоматически выбирать наиболее точный промпт/модель по публичному баллу.
