# Босс: пакет devkit

Коллеги из соседней смены хотят считать уровни в своих логах, но не хотят копировать твой файл:
им нужна одна команда, которая запускается из папки проекта.

Это четвёртый шаг проекта `devkit`: набор функций из `logtools.py` становится пакетом `devkit` с
точкой входа `python -m devkit`.

## Задача

Структура `work/devkit/` после этого шага:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    logs.py
```

- `devkit/__init__.py` - только докстрока модуля. Этот файл делает папку `devkit/` пакетом.
- `devkit/logs.py` - константа `LEVELS` и все функции шагов 1-3 с теми же подписями и тем же
  поведением, перенесённые из `logtools.py`.
- `logtools.py` - модуль совместимости, в котором остались только реэкспорты, по одному имени в
  строке, в явной форме:

```python
from devkit.logs import count_levels as count_levels
from devkit.logs import filter_records as filter_records
from devkit.logs import iter_records as iter_records
from devkit.logs import parse_line as parse_line
from devkit.logs import summarize_by_service as summarize_by_service
from devkit.logs import top_services as top_services
```

  Форма `import NAME as NAME` говорит линтерам и pyright, что имя импортировано, чтобы отдать его
  дальше, а не забыто.
- `devkit/__main__.py` - функция `main() -> None`, которую вызывает блок
  `if __name__ == "__main__": main()` в конце файла.

Команда `python -m devkit levels FILE` читает файл в UTF-8 и печатает по одной строке
`LEVEL COUNT` на каждый уровень в порядке `DEBUG`, `INFO`, `WARN`, `ERROR`, затем завершается с
кодом 0. Например, для лога с двумя записями `INFO`, одной `WARN` и пятью `ERROR`:

```sh
cd work/devkit
uv run --project ../.. python -m devkit levels app.log
```

```text
DEBUG 0
INFO 2
WARN 1
ERROR 5
```

`--project ../..` запускает команду в окружении набора (его корень на две папки выше
`work/devkit/`). Пока в `work/devkit/` нет своего `pyproject.toml`, простой `uv run` находит то
же окружение, но на последнем шаге проекта этот файл там появится, и простой `uv run` создал бы в
`work/devkit/` новое пустое окружение.

Любые другие аргументы (пропущен аргумент FILE, нет аргументов совсем, другая команда, лишний аргумент)
печатают в stderr сообщение об использовании, которое начинается с `usage: devkit`, ничего не
печатают в stdout и завершают процесс с кодом 2. Подойдёт одна строка
`usage: devkit levels FILE`: это формат `argparse`, на который команда перейдёт на следующем
шаге.

Флаги `--help` и `-h` в контракт не входят: проверка их не вызывает, и обрабатывать их можно как
угодно. На следующем шаге `argparse` печатает справку в stdout и завершает процесс с кодом 0.

Внутри пакета импортируй функции по полному пути `from devkit.logs import count_levels`.
`python -m devkit` запускают из `work/devkit/`: эта папка попадает в начало `sys.path`, и пакет
`devkit` находится по имени.

## Как проверить

```sh
uv run pycourse start boss-devkit-package
uv run pycourse check boss-devkit-package
uv run pycourse hint boss-devkit-package
```

Тесты запускают `python -m devkit` отдельным процессом из папки `work/devkit/` и загружают
`work/devkit/logtools.py`; пример лога для них лежит в `tests/data/service.log` упражнения.
Проверки прошлых шагов `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary` и `uv run pycourse check boss-log-pipeline` тоже должны
проходить: они по-прежнему загружают `logtools.py`.

## Переход с прошлого шага

- Остаётся: файл `logtools.py` с теми же подписями и поведением, теперь как реэкспорты из
  `devkit.logs`:
  - `count_levels(text: str) -> dict[str, int]`;
  - `parse_line(line: str) -> tuple[str, str, str, str] | None`;
  - `summarize_by_service(text: str) -> dict[str, dict[str, int]]`;
  - `iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]`;
  - `filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`;
  - `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`.
- Появляется: пакет `devkit/` с файлами `devkit/__init__.py` (докстрока),
  `devkit/logs.py` (`LEVELS = ("DEBUG", "INFO", "WARN", "ERROR")`, импорт
  `from collections.abc import Collection, Iterable, Iterator` и функции выше),
  `devkit/__main__.py` с `main() -> None` и команда `python -m devkit levels FILE`, которая
  печатает строки `LEVEL COUNT` и завершается с кодом 0; ошибка использования - сообщение
  `usage: devkit ...` в stderr и код 2.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-devkit-package --scaffold` даёт
  заготовку только с заглушками и не трогает твои файлы. `start` создаст новые файлы пакета с
  заглушками, но оставит твой рабочий `logtools.py`: перенеси его функции в `devkit/logs.py` и
  замени их в `logtools.py` строками реэкспорта.
