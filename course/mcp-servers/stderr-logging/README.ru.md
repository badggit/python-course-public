# Лог в stderr

Это продолжение урока "stdout - канал протокола": у MCP-сервера stdout читает клиент, поэтому
отладку и логи пишут в stderr.

## Задача

В файле `solution.py` напиши функцию `report(message: str) -> None`. Она пишет `message` в stderr
одной строкой: текст и перевод строки `\n` в конце. В stdout функция не пишет ничего и ничего не
возвращает (`None`).

- `message` - текст одной строки: переводов строки в нём нет, но он может быть пустым.
- Каждый вызов даёт ровно одну строку, даже если `message` пустая.
- Сообщение пишется как есть, без префиксов и времени.

```python
report("api slow")
report("auth down")
# stderr:
# api slow
# auth down
# stdout: пусто
```

## Как проверить

```sh
uv run pycourse start stderr-logging
uv run pycourse check stderr-logging
uv run pycourse hint stderr-logging
```

`start` создаёт `work/stderr-logging/solution.py` с заглушкой.
