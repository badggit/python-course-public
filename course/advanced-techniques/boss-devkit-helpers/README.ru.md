# Босс: повтор и замер

Сеть иногда моргает: запрос падает, а через секунду проходит. Дежурный хочет, чтобы `devkit`
сам повторял такие вызовы и показывал, сколько длилась каждая операция.

Это десятый шаг проекта `devkit`: модуль `devkit/helpers.py` с декоратором повтора и
менеджером контекста для замера времени. Имя и докстрока обёрнутой функции должны остаться
прежними.

## Задача

Структура `work/devkit/` после этого шага:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    aio.py
    api.py
    cli.py
    helpers.py
    logs.py
    report.py
    repos.py
```

Файлы шагов 1-9 остаются как были. Новый файл `devkit/helpers.py` содержит:

- `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]` -
  фабрика декораторов: `@retry(3)` над `def` даёт функцию с теми же аргументами и тем же
  результатом. Правила:
  - всего не больше `times` вызовов исходной функции, каждый с теми же аргументами; первый
    успешный вызов сразу возвращает свой результат, пауз между вызовами нет;
  - повтор идёт только для исключений из кортежа `exceptions`, как в `except exceptions:`:
    подкласс типа из кортежа тоже считается. Любое другое исключение уходит наружу сразу после
    вызова, в котором оно возникло. Значение по умолчанию `(Exception,)` не ловит исключения,
    которые не наследуют `Exception`, например `KeyboardInterrupt` и `SystemExit`;
  - если упали все `times` вызовов, наружу уходит исключение последнего вызова, тот же объект,
    а не новый и не обёрнутый;
  - `times` меньше 1 бросает `ValueError` сразу в `retry(times)`, до того как декоратор
    получит функцию;
  - обёртка сделана с `functools.wraps`: у результата те же `__name__` и `__doc__`, что у
    исходной функции, а `__wrapped__` - сама исходная функция;
- `@contextmanager def timed(label: str) -> Generator[None]` - менеджер контекста для
  `with timed("load repos"):`. Значение в `as` - `None`. Когда блок заканчивается, `timed`
  пишет в `sys.stderr` одну строку `LABEL took S.SSS s` с переводом строки в конце (одна
  строка обещана для `label` без символов CR и LF: такой символ попадает в вывод как есть,
  например `timed("one\ntwo")` даёт две строки; такие метки вне задачи): `LABEL` -
  это `label`, `S.SSS` - время блока в секундах с тремя знаками после точки
  (`f"{seconds:.3f}"`), например `load repos took 0.012 s`. Время - разность двух вызовов
  `time.perf_counter()` (после `import time`, именно через модуль `time`): один при входе в
  блок, другой при выходе. До конца блока он ничего не пишет.
  Строка пишется и тогда, когда блок бросает исключение, а само исключение уходит наружу как
  есть: `timed` его не глотает и не заменяет. В `sys.stdout` `timed` не пишет ничего: с шага 12
  stdout занят протоколом MCP. Тип результата - `Generator[None]`, а не `Iterator[None]`:
  pyright в строгом режиме считает `Iterator` у функции с `@contextmanager` устаревшим.

## Как проверить

```sh
uv run pycourse start boss-devkit-helpers
uv run pycourse check boss-devkit-helpers
uv run pycourse hint boss-devkit-helpers
```

Тесты не вызывают `sleep`, а точную длительность проверяют только поддельными часами. Одна
проверка подменяет `time.perf_counter` часами, которые показывают `1.0`, пока тест внутри блока `with` их не переключит, и `3.5`
после этого. Внутри блока должно быть ровно одно чтение часов, после выхода ровно два, и
тест ждёт строку `load repos took 2.500 s`; поэтому другие часы (`time.time()`, `time.monotonic()`) и
`from time import perf_counter` (имя, взятое до подмены) эту проверку не пройдут. В остальных
проверках у строки `timed` проверяется только формат: две проверки формата зовут `timed` с
настоящим `time.perf_counter()`, поэтому число секунд там любое. Тесты декорируют
поддельную функцию, которая падает заданными исключениями и считает свои вызовы, и читают
stdout и stderr через `capsys` из pytest.

Проверки прошлых шагов `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client` и `uv run pycourse check boss-async-fetch` тоже должны
проходить.

## Переход с прошлого шага

- Остаётся: `logtools.py` с шестью строками реэкспорта из `devkit.logs`, `devkit/__init__.py`
  (докстрока), `devkit/logs.py`, `devkit/cli.py` и `devkit/__main__.py` с подкомандами
  `levels`, `services` и `top`; `devkit/repos.py` с `@dataclass(frozen=True) class Repo` и
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` и
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/report.py` с первой
  строкой `# pyright: strict`; `devkit/api.py` с `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` и
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`; `devkit/aio.py` с
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` и
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`. Тесты
  этого шага их не вызывают, их проверяют тесты прошлых шагов.
- Появляется: файл `devkit/helpers.py` с
  `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]`
  и `@contextmanager def timed(label: str) -> Generator[None]`. При выходе из блока `with`,
  в том числе по исключению, `timed` пишет в stderr одну строку `LABEL took S.SSS s` и
  перевод строки.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-devkit-helpers --scaffold`
  даёт заготовку только с заглушками и не трогает твои файлы. `start` добавит только новый
  `devkit/helpers.py` с заглушками, остальные твои файлы останутся как есть.
