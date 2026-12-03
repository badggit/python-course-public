# Босс: командная строка devkit

Скрипты дежурства теперь вызывают `devkit` сами и решают по коду выхода, что делать дальше, поэтому
молчаливый сбой или ошибка в stdout ломают им всю цепочку.

Это пятый шаг проекта `devkit`: у команды появляются подкоманды на `argparse`, понятные ошибки в
stderr и честные коды выхода.

## Задача

Структура `work/devkit/` после этого шага:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    cli.py
    logs.py
```

`logtools.py`, `devkit/__init__.py` и `devkit/logs.py` остаются как на прошлом шаге. Новый файл
`devkit/cli.py` содержит:

- `class DevkitError(Exception)` - ошибка, о которой командная строка сообщает пользователю;
- `read_log(path: str | Path) -> str` - читает файл в UTF-8 и возвращает его текст. `OSError`
  (файла нет, это папка, нет прав) и `UnicodeDecodeError` (байты не UTF-8) превращаются в
  `DevkitError` с текстом `cannot read PATH: REASON`, где `PATH` - путь в том виде, в котором его
  передали, а `REASON` - текст исходного исключения (`str(error)`). Новая ошибка бросается через
  `raise ... from error`, поэтому исходная лежит в её `__cause__`;
- `main(argv: list[str] | None = None) -> int` - разбирает аргументы через `argparse` с
  `prog="devkit"` и `color=False` и возвращает код выхода. С Python 3.14 `argparse` красит
  usage и ошибки кодами ANSI, если окружение просит цвет, например `PYTHON_COLORS=1`; тест
  задаёт `PYTHON_COLORS=1` и ждёт сообщение без цвета, а `color=False` цвет выключает и тогда. Подкоманды флаг `color` наследуют. `argv=None` значит аргументы процесса (`sys.argv[1:]`). При прямом
  вызове `main` возвращает 0 при успехе и 1 при `DevkitError`, а ошибка аргументов `argparse`
  бросает `SystemExit(2)`, а не возвращает 2.

`devkit/__main__.py` теперь только импортирует `main` из `devkit.cli` и передаёт её результат
процессу: `if __name__ == "__main__": raise SystemExit(main())`. Функция `main` шага 4 из этого
файла уходит. В твоём `__main__.py` подходят обе формы импорта: `from devkit.cli import main`
и `from devkit.cli import main as main`. В заготовке стоит вторая, явная форма: она говорит
линтеру, что имя нужно, пока блока запуска ещё нет.

Подкоманды (каждая читает `FILE` через `read_log`):

- `levels FILE` - по одной строке `LEVEL COUNT` на каждый уровень в порядке `DEBUG`, `INFO`,
  `WARN`, `ERROR`, ноль включительно (вывод шага 4 не меняется);
- `services FILE` - по одной строке на сервис в алфавитном порядке сервисов:
  `SERVICE DEBUG=n INFO=n WARN=n ERROR=n`, где `n` - число записей уровня, ноль включительно.
  В выводе только сервисы, у которых есть хотя бы одна запись; для лога без записей вывод пуст;
- `top FILE --level LEVEL [--limit N]` - строки `SERVICE COUNT` из
  `top_services(text, LEVEL, N)`: по убыванию числа записей, при равенстве по имени сервиса от A
  до Z, не больше `N` строк. `--level` обязателен и принимает только `DEBUG`, `INFO`, `WARN`,
  `ERROR` (`choices`). `--limit` - целое число (`type=int`), по умолчанию 3, и не меньше 1.
  Опции можно писать до и после `FILE`. Если записей уровня нет, вывод пуст.

Каждая строка вывода заканчивается переводом строки `\n`, поля разделены одним пробелом.

Пример для лога с двумя записями `INFO`, одной `WARN` и пятью `ERROR`:

```sh
cd work/devkit
uv run --project ../.. python -m devkit services app.log
uv run --project ../.. python -m devkit top app.log --level ERROR --limit 2
```

```text
api DEBUG=0 INFO=1 WARN=0 ERROR=3
billing DEBUG=0 INFO=1 WARN=0 ERROR=1
worker DEBUG=0 INFO=0 WARN=1 ERROR=1
api 3
billing 1
```

`--project ../..` оставляет команды в окружении набора и после последнего шага проекта, когда
в `work/devkit/` появится свой `pyproject.toml`.

Коды выхода и потоки:

- Успех: вывод в stdout, в stderr ничего, `main` возвращает 0.
- `DevkitError`: одна строка `devkit: MESSAGE` в stderr (например,
  `devkit: cannot read app.log: [Errno 2] No such file or directory: 'app.log'`), в stdout
  ничего, без трассировки, `main` возвращает 1. Одна строка обещана для путей без переводов
  строки: путь с символом CR или LF попадает в сообщение как есть, такие пути вне задачи.
- Ошибка использования (нет подкоманды или `FILE`, другая подкоманда, лишний аргумент, уровень не
  из списка, нет `--level`, `--limit` не целое число или меньше 1): сообщение `argparse` в
  stderr, которое начинается с `usage: devkit`, в stdout ничего, код выхода 2. Аргументы
  проверяются до чтения файла: при неверном уровне код 2, даже если файла нет.

Флаги `--help` и `-h` в контракт не входят: `argparse` печатает справку в stdout и завершает
процесс с кодом 0, и проверка их не вызывает.

## Как проверить

```sh
uv run pycourse start boss-devkit-cli
uv run pycourse check boss-devkit-cli
uv run pycourse hint boss-devkit-cli
```

Тесты запускают `python -m devkit` отдельным процессом из папки `work/devkit/`, а `read_log` и
`main` вызывают напрямую из `work/devkit/devkit/cli.py`; пример лога лежит в
`tests/data/service.log` упражнения. Проверки прошлых шагов `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline` и
`uv run pycourse check boss-devkit-package` тоже должны проходить.

## Переход с прошлого шага

- Остаётся: `logtools.py` с шестью строками реэкспорта из `devkit.logs`, `devkit/__init__.py`
  (докстрока), `devkit/logs.py` с `LEVELS` и функциями `count_levels(text: str) -> dict[str, int]`,
  `parse_line(line: str) -> tuple[str, str, str, str] | None`,
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]`,
  `iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]`,
  `filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`
  и `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`; команда
  `python -m devkit levels FILE` с тем же выводом `LEVEL COUNT` и код 2 с сообщением
  `usage: devkit ...` в stderr при ошибке использования.
- Появляется: файл `devkit/cli.py` с `class DevkitError(Exception)`,
  `read_log(path: str | Path) -> str` и `main(argv: list[str] | None = None) -> int`; подкоманды
  `services FILE` (строки `SERVICE DEBUG=n INFO=n WARN=n ERROR=n`) и
  `top FILE --level LEVEL [--limit N]` (строки `SERVICE COUNT`); ошибка чтения - строка
  `devkit: cannot read PATH: REASON` в stderr и код 1; `devkit/__main__.py` с
  `from devkit.cli import main as main` и `if __name__ == "__main__": raise SystemExit(main())`.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-devkit-cli --scaffold` даёт
  заготовку только с заглушками и не трогает твои файлы. `start` создаст `devkit/cli.py` с
  заглушками, но оставит твой рабочий `devkit/__main__.py` шага 4: замени его функцию `main`
  импортом из `devkit.cli` и блоком запуска.
