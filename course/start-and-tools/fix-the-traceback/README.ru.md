# Почини трассировку

Дежурный завёл скрипт для отчёта по логу, и он падает на первой же строке сводки. Тебе нужно
прочитать трассировку и починить функцию.

## Задача

В файле `solution.py` уже есть функция `summary_line(level: str, count: int) -> str`, но она
падает. Запусти проверку и найди в её выводе отчёт об упавшем тесте. Последняя строка всего
вывода - сводка `3 failed`, а нужные ориентиры стоят выше, в подробностях падения:

```text
>       return level + ": " + count + " lines"
               ^^^^^^^^^^^^^^^^^^^^
E       TypeError: can only concatenate str (not "int") to str

solution.py:3: TypeError
```

Знак `>` отмечает строку кода, которая упала, строка с `E` называет тип исключения и сообщение,
а `solution.py:3` - файл и номер строки.

Функция должна возвращать строку сводки по уровню лога:

- `summary_line("ERROR", 3)` - `"ERROR: 3 lines"`;
- `summary_line("WARN", 0)` - `"WARN: 0 lines"`;
- `summary_line("ERROR", 1)` - `"ERROR: 1 line"`: для одной строки слово в единственном числе.

`level` - один из уровней `DEBUG`, `INFO`, `WARN`, `ERROR`, `count` - целое число не меньше нуля.

## Как проверить

```sh
uv run pycourse start fix-the-traceback
uv run pycourse check fix-the-traceback
uv run pycourse hint fix-the-traceback
```

`start` создаёт `work/fix-the-traceback/solution.py` с падающей версией функции. В выводе
`check` у каждого упавшего теста есть блок с `>`, строкой `E` и `solution.py:3`.
