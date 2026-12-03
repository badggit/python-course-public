# Босс: первый инструмент

ИИ-ассистент команды умеет вызывать инструменты по MCP, но `devkit` пока умеет говорить только
с человеком в терминале. Дежурный хочет спросить ассистента "сколько ошибок в этом логе?" и
получить ответ от того же кода, что считает уровни в `python -m devkit levels FILE`.

Это двенадцатый шаг проекта `devkit`: модуль `devkit/server.py` с MCP-сервером и его первым
инструментом `log_levels`. Тестов pytest у этого шага нет: проверку делает настоящий MCP-клиент,
который запускает твой сервер и вызывает инструмент.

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
    server.py
    toolspec.py
```

Файлы шагов 1-11 остаются как были. Новый файл `devkit/server.py`:

- создаёт сервер `server = MCPServer("devkit")` (`from mcp.server.mcpserver import MCPServer`)
  и запускает его в блоке `if __name__ == "__main__":` вызовом `server.run()`. Без аргументов
  `run()` говорит по stdio: сообщения протокола приходят в stdin и уходят в stdout. Сервер
  запускается командой `python -m devkit.server` из `work/devkit/`;
- объявляет инструмент `@server.tool() def log_levels(text: str) -> dict[str, int]`. Он
  возвращает `count_levels(text)` из `devkit.logs`: всегда четыре ключа `DEBUG`, `INFO`,
  `WARN` и `ERROR`, уровень без записей даёт `0`. Строки, которые не записи (пустые,
  комментарии `#`, неизвестный уровень, меньше пяти полей), не считаются, как и на шаге 1.

SDK строит описание инструмента по коду функции: имя инструмента - имя функции, описание -
её докстрока, схема аргументов - из аннотации `text: str` (объект с обязательным строковым
полем `text`), схема результата (`outputSchema`) - из аннотации `-> dict[str, int]`. В ответе
есть две части: `content` с текстом и `structuredContent` с самим значением. Аннотация
возврата обязательна: только с ней SDK даёт инструменту `outputSchema` и заполняет
`structuredContent`. В этом упражнении `log_levels` возвращает обычный `dict`; по аннотации
`-> dict[str, int]` SDK строит `outputSchema` и сам кладёт этот словарь в `structuredContent`,
например `{"DEBUG": 0, "INFO": 2, "WARN": 1, "ERROR": 0}`. Обёртка
`{"result": value}` - тоже правило `structuredContent`, и оно зависит от аннотации: в mcp 2.3.0
инструмент, который возвращает `["abc"]` без аннотации возврата, даёт текст `abc` и не даёт
`structuredContent` вовсе, а с `-> list[str]` даёт `structuredContent` `{"result": ["abc"]}`.
На этом шаге списков нет. Проверка этого шага принимает и JSON из текстовой части, поэтому
забытую аннотацию она не заметит; её заметят тесты шага 13, которые читают только
`structuredContent` и `outputSchema`.

stdout сервера - канал протокола. Пока сервер работает, SDK направляет дескриптор stdout
процесса в stderr, а после выхода возвращает его на место. Куда попадёт текст `print()`,
решается в момент, когда буфер `sys.stdout` пишется в дескриптор, а не в момент вызова.
Проверка запускает сервер с `PYTHONUNBUFFERED=1`, поэтому каждый `print()` пишется сразу:
`print()` при импорте модуля, до `server.run()`, попадает в канал протокола, клиент читает
его как сломанное сообщение, и проверка на этом останавливается; `print()` внутри
инструмента уходит в stderr, протокол не ломает, но и в ответ инструмента не попадает. С
обычным pipe без этой переменной stdout буферизуется блоками, и картина другая: строка,
напечатанная до `server.run()`, может уйти в stderr, если буфер сбросится во время работы
сервера, а строка из инструмента может попасть в stdout при выходе, когда дескриптор уже
вернули. Поэтому отладочный вывод пиши в `sys.stderr` явно (`timed` из шага 10 так и
делает): так он ведёт себя одинаково при любом запуске.

## Как проверить

```sh
uv run pycourse start boss-mcp-tools
uv run pycourse check boss-mcp-tools
uv run pycourse hint boss-mcp-tools
```

`pycourse check` запускает `python -m devkit.server` в `work/devkit/`, проходит инициализацию
MCP, ищет `log_levels` в списке инструментов и вызывает его на нескольких логах с аргументом
`{"text": "..."}`. Каждый результат сравнивается с ожидаемым JSON-объектом целиком: ключи,
значения и типы (`0` и `false` - разные значения). Среди логов есть лог со всеми уровнями,
лог без одного из уровней и лог только из пустых и неподходящих строк.

Проверки прошлых шагов `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client`, `uv run pycourse check boss-async-fetch`,
`uv run pycourse check boss-devkit-helpers` и `uv run pycourse check boss-tool-registry` тоже
должны проходить.

## Переход с прошлого шага

- Остаётся: `devkit/logs.py` с `count_levels(text: str) -> dict[str, int]` - инструмент этого
  шага возвращает её результат. Остальное проверяют тесты прошлых шагов: `logtools.py` с шестью
  строками реэкспорта из `devkit.logs`, `devkit/__init__.py` (докстрока), `devkit/cli.py` и
  `devkit/__main__.py` с подкомандами `levels`, `services` и `top`; `devkit/repos.py` с
  `@dataclass(frozen=True) class Repo` и
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` и
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/report.py` с первой
  строкой `# pyright: strict`; `devkit/api.py` с `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` и
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`; `devkit/aio.py` с
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` и
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`;
  `devkit/helpers.py` с
  `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]`
  и `@contextmanager def timed(label: str) -> Generator[None]`;
  `devkit/toolspec.py` с `class ToolError(Exception)`,
  `tool_schema(func: Callable[..., object]) -> dict[str, object]` и `class ToolRegistry`.
- Появляется: файл `devkit/server.py` с `server = MCPServer("devkit")`,
  `@server.tool() def log_levels(text: str) -> dict[str, int]` и запуском `server.run()` в
  блоке `if __name__ == "__main__":`; команда запуска `python -m devkit.server`.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-mcp-tools --scaffold` даёт
  заготовку только с заглушками и не трогает твои файлы. `start` добавит только новый
  `devkit/server.py`: в нём уже есть запуск пустого сервера без инструментов, остальные твои
  файлы останутся как есть.
