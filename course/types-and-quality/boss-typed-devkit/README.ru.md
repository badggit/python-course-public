# Босс: типизированный devkit

`devkit` стал общим инструментом команды, и любая правка может сломать чужой скрипт: пусть
pyright ловит такие ошибки раньше дежурного.

Это седьмой шаг проекта `devkit`: отчёт по сервисам описан типами `Protocol` и `TypedDict`, а
файл отчёта проходит строгую проверку pyright.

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
    report.py
    repos.py
```

Файлы шагов 1-6 остаются как были. Новый файл `devkit/report.py` начинается строкой-комментарием
`# pyright: strict` (первая строка файла) и содержит:

- `class LogSource(Protocol)` с методом `def read_text(self) -> str: ...` - всё, у чего есть такой
  метод, например `pathlib.Path` или свой класс без наследования. `read_text()` вызывается без
  аргументов, поэтому для `Path` кодировку выбирает интерпретатор: Python 3.15 по умолчанию
  работает в режиме UTF-8, а если его выключить (`PYTHONUTF8=0`), `Path` читается в кодировке
  локали;
- `class ServiceReport(TypedDict)` с полями в этом порядке: `service: str`,
  `counts: dict[str, int]`, `total: int`;
- `build_report(source: LogSource) -> list[ServiceReport]` - читает текст лога через
  `source.read_text()` (один вызов) и возвращает по одному отчёту на сервис в алфавитном порядке
  сервисов. Записи лога считаются по правилам прошлых шагов, как в `summarize_by_service`. В
  `counts` всегда четыре ключа `DEBUG`, `INFO`, `WARN`, `ERROR` в этом порядке, ноль
  включительно, значения - `int`; `total` - сумма `counts` (`int`). В отчёт попадают только
  сервисы, у которых есть хотя бы одна запись; для лога без записей результат - пустой список;
- `worst_service(reports: Sequence[ServiceReport]) -> str | None` - имя сервиса с наибольшим
  числом записей `ERROR` (`counts["ERROR"]`). При равенстве побеждает имя, которое раньше по
  алфавиту, в каком бы порядке ни шли отчёты. Если ни у одного отчёта нет записей `ERROR` (или
  список пуст), результат `None`. Отчёты на входе имеют все четыре ключа в `counts`, как у
  `build_report`.

Например, для лога с записями `ERROR` у `api` (2), `billing` (2) и тремя `WARN` у `cron`
`worst_service(build_report(source))` вернёт `"api"`.

Своя команда проверки типов из папки `work/devkit/`:

```sh
cd work/devkit
uv run --project ../.. pyright devkit/report.py
```

Она должна завершиться с кодом 0 (`0 errors`). pyright запускается из `work/devkit/`, поэтому
`from devkit.logs import ...` в `report.py` находится. `--project ../..` берёт окружение набора
(его корень на две папки выше): на последнем шаге в `work/devkit/` появится свой
`pyproject.toml`, и простой `uv run` создал бы там новое пустое окружение без pyright. pyright
входит в зависимости набора; ему нужен Node.js в PATH (см. установку в README набора): без
команды `node` тест сразу падает с сообщением `Node.js is required for this boss`, а не скачивает
Node.js сам. Тест запускает pyright с
`PYRIGHT_PYTHON_IGNORE_WARNINGS=1`, чтобы он не ходил в PyPI проверять новую версию, и убирает
из его окружения остальные переменные `PYRIGHT_PYTHON_*`: тест всегда берёт pyright из набора и
`node` из PATH. Сам тест запускает `python -P -m pyright`: флаг `-P` не кладёт папку запуска в
`sys.path`, поэтому твой файл `pyright.py` в `work/devkit/` не подменит pyright. Команда `pyright`
выше тоже не смотрит в эту папку.

Потом тест копирует все файлы `.py` и `.pyi` папки работы с сохранением структуры (`devkit/`,
`logtools.py` и твои вспомогательные модули; `tests/`, `__pycache__` и скрытые папки вроде
`.venv` не копируются) во временную папку вместе с файлом
`tests/data/typed_caller.py` упражнения под случайным именем вида `_pycourse_typed_caller_....py`,
чтобы не затереть твой файл с тем же именем (в нём тоже `# pyright: strict`), и запускает pyright там
на обоих файлах. Этот файл импортирует `LogSource`, `ServiceReport`, `build_report` и
`worst_service`, передаёт объект класса-источника без наследования от `LogSource` и кладёт результаты в
переменные объявленных типов, например `name: str | None = worst_service(reports)`. Поэтому
слишком широкая аннотация вроде `-> object` проходит проверку самого `report.py`, но не теста.
Ещё он импортирует `Repo` из `devkit/repos.py` шага 6 и через `typing.assert_type` сверяет типы
пяти полей: `name: str`, `language: str`, `stars: int`, `archived: bool` и
`topics: tuple[str, ...]`. Тесты шага 6 проверяют только значения во время работы, а аннотации
полей проверяет этот шаг; pyright видит `devkit/repos.py`, потому что он лежит в копии.

## Как проверить

```sh
uv run pycourse start boss-typed-devkit
uv run pycourse check boss-typed-devkit
uv run pycourse hint boss-typed-devkit
```

Тесты загружают `work/devkit/devkit/report.py`, вызывают его функции с объектом `pathlib.Path` и с объектом своего
класса-источника и запускают pyright отдельным процессом из папки `work/devkit/`; пример лога
лежит в `tests/data/service.log` упражнения. Проверки прошлых шагов
`uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline`, `uv run pycourse check boss-devkit-package`,
`uv run pycourse check boss-devkit-cli` и `uv run pycourse check boss-repo-models` тоже должны
проходить.

## Переход с прошлого шага

- Остаётся: `logtools.py` с шестью строками реэкспорта из `devkit.logs`, `devkit/__init__.py`
  (докстрока), `devkit/logs.py` с `LEVELS` и функциями шагов 1-3, в том числе
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]`; `devkit/cli.py` и
  `devkit/__main__.py` с подкомандами `levels`, `services` и `top`; `devkit/repos.py` с
  `Repo`, `load_repos` и `summarize_repos`. Шаг проверяет точные аннотации пяти полей `Repo`:
  `name: str`, `language: str`, `stars: int`, `archived: bool` и `topics: tuple[str, ...]`.
- Появляется: файл `devkit/report.py` с первой строкой `# pyright: strict`,
  `class LogSource(Protocol)` (`def read_text(self) -> str: ...`),
  `class ServiceReport(TypedDict)` (`service: str`, `counts: dict[str, int]`, `total: int`),
  `build_report(source: LogSource) -> list[ServiceReport]` и
  `worst_service(reports: Sequence[ServiceReport]) -> str | None`; команда
  `uv run --project ../.. pyright devkit/report.py` из `work/devkit/` завершается с кодом 0.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-typed-devkit --scaffold` даёт
  заготовку только с заглушками и не трогает твои файлы. `start` добавит только новый
  `devkit/report.py` с заглушками, остальные твои файлы останутся как есть.
