# Босс: конвейер записей лога

Логи выросли до гигабайтов, и читать их целиком в память больше нельзя: дежурному нужен конвейер,
который берёт строки открытого файла по одной и сразу отдаёт нужные записи, а для коротких
выгрузок - рейтинг сервисов, которые сыплют ошибками сильнее всех.

Это третий шаг проекта `devkit`: ты продолжаешь тот же `logtools.py` в `work/devkit/`.

## Задача

В `logtools.py` появляются три функции. Типы для подписей импортируй так:

```python
from collections.abc import Collection, Iterable, Iterator
```

`iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]` - генератор записей.

- `lines` - любой итерируемый источник строк: список, открытый файл, другой генератор. Строки
  могут заканчиваться на `\n`.
- Каждая строка разбирается по правилам `parse_line`; строки, которые не записи, пропускаются
  молча.
- Генератор ленивый: сам вызов ничего не читает, а каждая следующая запись читает из `lines` ровно
  столько строк, сколько нужно до неё (пропущенные строки перед ней и её саму).

```python
records = iter_records(
    ["# header", "2026-01-05 09:00:01 INFO api request served in 12 ms"]
)
next(records)
# ('2026-01-05 09:00:01', 'INFO', 'api', 'request served in 12 ms')
```

`filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`
отбирает записи и тоже является генератором.

- `levels` и `service` передаются только по имени: `filter_records(records, levels={"ERROR"})`.
  Позиционный вызов `filter_records(records, {"ERROR"})` даёт `TypeError`.
- Запись проходит, если её уровень входит в `levels` и её сервис равен `service`. `None` значит
  "без этого фильтра", а пустая коллекция `levels` не пропускает ни одной записи.
- Порядок записей сохраняется.

`iter_records` и `filter_records` вместе обходят открытый файл построчно и не держат его в памяти:

```python
with open("app.log", encoding="utf-8") as log:
    for record in filter_records(iter_records(log), levels={"ERROR"}):
        print(record)
```

`top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]` - отдельная
операция над текстом, который уже прочитан в память целиком. Она возвращает пары
`(service, count)` для сервисов, у которых есть хотя бы одна запись уровня `level`.

- Сортировка: по числу записей от большего к меньшему, при равном числе - по имени сервиса от A
  к Z.
- В списке не больше `limit` пар; `limit` меньше 1 даёт `ValueError`.
- Нет ни одной записи уровня - пустой список `[]`.

```python
top_services(
    "2026-01-05 09:00:01 ERROR worker job 88 failed\n"
    "2026-01-05 09:00:02 ERROR api upstream returned 502\n"
    "2026-01-05 09:00:03 ERROR api upstream returned 503\n"
    "2026-01-05 09:00:04 ERROR billing payment declined\n",
    "ERROR",
)
# [('api', 2), ('billing', 1), ('worker', 1)]
```

`parse_line`, `count_levels` и `summarize_by_service` остаются с прежним поведением. Удобно,
когда все функции, которые читают текст, идут через `iter_records`.

## Как проверить

```sh
uv run pycourse start boss-log-pipeline
uv run pycourse check boss-log-pipeline
uv run pycourse hint boss-log-pipeline
```

Тесты загружают `work/devkit/logtools.py`, а пример лога для них лежит в `tests/data/service.log`
упражнения. Проверки прошлых шагов `uv run pycourse check boss-log-levels` и
`uv run pycourse check boss-log-summary` тоже должны проходить.

## Переход с прошлого шага

- Остаётся: файл `logtools.py` и функции `count_levels(text: str) -> dict[str, int]`,
  `parse_line(line: str) -> tuple[str, str, str, str] | None` и
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]` с тем же поведением.
- Появляется: в `logtools.py` импорт `from collections.abc import Collection, Iterable, Iterator`
  и функции `iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]`,
  `filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`
  и `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`.
  `iter_records` и `filter_records` - генераторы: они выдают записи в формате `parse_line`
  `(timestamp, level, service, message)` в исходном порядке. `top_services` возвращает не больше
  `limit` пар `(service, count)` для уровня `level`: по убыванию `count`, при равенстве - по
  возрастанию имени сервиса; при `limit < 1` - `ValueError`.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-log-pipeline --scaffold` даёт
  заготовку только с заглушками и не трогает твои файлы. Если `work/devkit/logtools.py` уже есть,
  `start` его не перезапишет: допиши новые функции в свой файл.
