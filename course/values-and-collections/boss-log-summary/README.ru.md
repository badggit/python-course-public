# Босс: сводка лога по сервисам

Теперь лог присылают сразу несколько сервисов, и дежурный хочет видеть ошибки каждого отдельно, а
не одну общую кучу.

Это второй шаг проекта `devkit`: ты продолжаешь тот же `logtools.py` в `work/devkit/`.

## Задача

В `logtools.py` появляются две функции.

`parse_line(line: str) -> tuple[str, str, str, str] | None` разбирает одну строку лога в запись
`(timestamp, level, service, message)` или возвращает `None`, если строка не запись.

- `timestamp` - дата и время, склеенные одним пробелом: `"2026-01-05 09:00:01"`.
- `message` - весь остаток строки с пробелами внутри как есть, даже двойными.
- Правила записи те же, что в прошлом шаге, и в том же порядке. Сначала строка, у которой
  `line.strip().startswith("#")`, - комментарий и даёт `None`, даже если поля подходят. Потом
  строка - запись, если `line.strip().split(maxsplit=4)` даёт ровно 5 частей и третья часть -
  один из уровней `DEBUG`, `INFO`, `WARN`, `ERROR`. Пустые строки, неизвестный уровень или
  уровень в другом регистре и строки меньше чем из 5 полей тоже дают `None`.

```python
parse_line("2026-01-05 09:00:01 INFO api request served in 12 ms")
# ('2026-01-05 09:00:01', 'INFO', 'api', 'request served in 12 ms')
parse_line("# ignored ERROR api message")
# None
```

Вторая строка даёт `None`, хотя `split` даёт 5 частей с `ERROR` на третьем месте: она
начинается с `#`, а комментарий проверяется раньше записи.

`summarize_by_service(text: str) -> dict[str, dict[str, int]]` считает записи каждого уровня
отдельно для каждого сервиса.

- Ключи внешнего словаря - сервисы в алфавитном порядке. Сервис попадает в сводку, только если у
  него есть хотя бы одна запись.
- У каждого сервиса свой словарь со всеми четырьмя уровнями в порядке `DEBUG`, `INFO`, `WARN`,
  `ERROR`, уровень без записей даёт `0`.
- Пустой текст даёт пустой словарь `{}`.

```python
summarize_by_service(
    "2026-01-05 09:00:01 INFO worker job 88 started\n"
    "2026-01-05 09:00:02 ERROR billing payment declined\n"
)
# {'billing': {'DEBUG': 0, 'INFO': 0, 'WARN': 0, 'ERROR': 1},
#  'worker': {'DEBUG': 0, 'INFO': 1, 'WARN': 0, 'ERROR': 0}}
```

`count_levels` из прошлого шага остаётся и считает те же записи. Удобно, когда обе функции
разбирают строки через `parse_line`.

## Как проверить

```sh
uv run pycourse start boss-log-summary
uv run pycourse check boss-log-summary
uv run pycourse hint boss-log-summary
```

Тесты загружают `work/devkit/logtools.py`, а пример лога для них лежит в `tests/data/service.log`
упражнения. Проверка прошлого шага `uv run pycourse check boss-log-levels` тоже должна проходить.

## Переход с прошлого шага

- Остаётся: файл `logtools.py` и функция `count_levels(text: str) -> dict[str, int]` с тем же
  поведением.
- Появляется: в `logtools.py` функции `parse_line(line: str) -> tuple[str, str, str, str] | None`
  и `summarize_by_service(text: str) -> dict[str, dict[str, int]]`. `parse_line` возвращает
  кортеж `(timestamp, level, service, message)`, а для пустой, закомментированной или
  неправильной строки - `None`. `summarize_by_service` возвращает сервисы в алфавитном порядке; у
  каждого сервиса все четыре уровня `DEBUG`, `INFO`, `WARN`, `ERROR` в этом порядке, у уровня без
  записей значение `0`.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-log-summary --scaffold` даёт
  заготовку только с заглушками и не трогает твои файлы. Если `work/devkit/logtools.py` уже есть,
  `start` его не перезапишет: допиши новые функции в свой файл.
