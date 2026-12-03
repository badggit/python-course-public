# Босс: весь набор

Ассистент команды уже считает уровни лога через `log_levels`. Теперь дежурный хочет отдать
команде `devkit` целиком: один проект с описанием в `pyproject.toml`, две команды запуска и
сервер, в котором ассистенту доступны все инструменты - уровни, сводка по сервисам, самые
шумные сервисы и сводка по репозиториям.

Это тринадцатый и последний шаг проекта `devkit`: файл `pyproject.toml`, функция `main()` в
`devkit/server.py` и ещё три инструмента сервера.

## Задача

Структура `work/devkit/` после этого шага:

```text
work/devkit/
  pyproject.toml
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

Файлы шагов 1-11 остаются как были. В корне `work/devkit/` уже лежит `pyproject.toml` с
таблицей `[project]`. Собери этот файл до конца, TOML пишешь сам:

- `[project]` - обязательные поля `name = "devkit"`, `version = "1.0.0"` и
  `requires-python = ">=3.15"`, как в готовом файле; другие метаданные (например,
  `description`) добавлять можно;
- `[project.scripts]` - ровно две точки входа: команда `devkit` вызывает `main` из
  `devkit.cli`, команда `devkit-server` вызывает `main` из `devkit.server`; значение каждой
  записи - строка вида `"module:function"`;
- `[tool.devkit.server]` - ключ `tools`, список строк с именами инструментов сервера ровно в
  таком порядке: `log_levels`, `service_summary`, `top_services`, `repo_summary`.

Объявить точки входа - не то же, что установить команды. В npm в `node_modules/.bin` лежат
команды локально установленных зависимостей, и их запускают через `npm run` или `npm exec`;
простой `npm install` в корне пакета не кладёт туда команды из `bin` самого этого пакета. В
Python команды создаёт установщик пакета: он кладёт их в папку скриптов окружения, например
`.venv/bin`, и по имени они запускаются, только когда эта папка есть в `PATH` (например,
после активации окружения). В этом шаге ничего устанавливать не нужно: проверка сама вызывает
Python-функцию, указанную в `devkit-server`. С этим `pyproject.toml` команда
`uv run devkit-server` не сработает: без `[build-system]` uv не устанавливает проект как пакет
и команд не создаёт. Чтобы запустить `devkit-server` в другом окружении, туда нужно установить
сам пакет и MCP SDK (`mcp`), иначе команды не будет или импорт сервера упадёт.

Ещё одно следствие: `uv run` внутри `work/devkit/` теперь находит этот `pyproject.toml` и
создаёт там новое пустое окружение без зависимостей набора. Поэтому команды прошлых шагов
из `work/devkit/` идут через `uv run --project ../..` (окружение набора), а команды
`uv run pycourse ...` запускай из корня набора.

В `devkit/server.py` к инструменту `log_levels` шага 12 добавляются:

- `def main() -> None` - запускает сервер вызовом `server.run()` (stdio). Блок
  `if __name__ == "__main__":` может вызывать `main()` или `server.run()`;
- `@server.tool() def service_summary(text: str) -> dict[str, dict[str, int]]` - возвращает
  `summarize_by_service(text)` из `devkit.logs`: сервисы по алфавиту, у каждого четыре уровня;
- `@server.tool() def top_services(text: str, level: str, limit: int = 3) -> list[str]` -
  имена не больше `limit` сервисов с самым большим числом записей уровня `level`, в порядке
  `top_services(text, level, limit)` из `devkit.logs` (больше записей - раньше, при равенстве
  по алфавиту), без чисел. Аргумент `limit` можно не передавать, тогда он равен 3;
- `@server.tool() def repo_summary(repos_json: str) -> dict[str, int]` - `repos_json` - это
  строка с JSON-текстом объекта `{"repos": [...]}` в формате шага 6 (не сам объект). Инструмент
  разбирает её, строит `Repo` для каждой записи по правилам `load_repos` и возвращает
  `summarize_repos(...)`: число активных репозиториев по языкам, языки по алфавиту. Если все
  репозитории в архиве, результат - пустой объект `{}`. Повтор имени, как и в `load_repos`,
  бросает `ValueError`: SDK превращает его в ответ инструмента с `isError: true`.

Как результаты приходят клиенту: `dict[str, int]` и `dict[str, dict[str, int]]` - обычным
JSON-объектом, а список `top_services` SDK оборачивает в объект `{"result": [...]}`, например
`{"result": ["api", "auth"]}`. Схемы аргументов SDK строит из аннотаций: у `top_services`
обязательны `text` и `level`, а у `limit` в схеме есть значение по умолчанию 3.

## Как проверить

```sh
uv run pycourse start boss-devkit-final
uv run pycourse check boss-devkit-final
uv run pycourse hint boss-devkit-final
```

Проверка идёт в два этапа. Сначала pytest: тесты читают `pyproject.toml` через `tomllib`,
запускают `python -m devkit.server` в `work/devkit/` отдельным процессом и говорят с ним по
stdio сами, без SDK: каждое сообщение JSON-RPC - одна строка JSON. Они проходят инициализацию
MCP, запрашивают список инструментов и вызывают `log_levels`, `service_summary`,
`top_services` с разными `limit` и `repo_summary`. Для `repo_summary` тесты проверяют
порядок ключей у двух активных репозиториев и ответ с `isError` для повторённого имени и для
`"stars": true`; учёт архивных репозиториев проверяют MCP-кейсы второго этапа. Ещё один запуск идёт через точку входа `devkit-server`:
тест берёт из `pyproject.toml` строку `"devkit.server:main"`, вызывает эту функцию без
аргументов в отдельном процессе и ждёт ответа на инициализацию, так что `main()` обязана
запускать сервер. Тесты читают `structuredContent` - результат уже после обработки SDK - и сравнивают счётчики вместе с JSON-типом. С аннотацией `-> dict[str, int]` SDK (mcp 2.3.0) сам приводит значения: `{"x": True}` даёт `{"x": 1}` в `structuredContent`, но `true` в текстовой части ответа. Каждое чтение ответа ждёт не больше 20 секунд, а процесс
сервера тесты всегда завершают сами. Если после выхода сервера его stdout или stderr не
закрываются 20 секунд (их держит открытыми дочерний процесс, который запустил сервер), тест
падает. Любая строка в stdout, которая не сообщение JSON-RPC, -
ошибка: stdout сервера остаётся каналом протокола. Потом, если тесты прошли, настоящий MCP-клиент вызывает
`repo_summary` на нескольких списках репозиториев и сравнивает результат с ожидаемым
JSON-объектом целиком.

Проверки прошлых шагов `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client`, `uv run pycourse check boss-async-fetch`,
`uv run pycourse check boss-devkit-helpers`, `uv run pycourse check boss-tool-registry` и
`uv run pycourse check boss-mcp-tools` тоже должны проходить.

## Переход с прошлого шага

- Остаётся: `devkit/server.py` с `server = MCPServer("devkit")` и
  `@server.tool() def log_levels(text: str) -> dict[str, int]`; `devkit/logs.py` с
  `count_levels(text: str) -> dict[str, int]`,
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]` и
  `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`;
  `devkit/repos.py` с `@dataclass(frozen=True) class Repo` и
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` и
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/cli.py` с
  `main(argv: list[str] | None = None) -> int` - на неё указывает точка входа `devkit`.
  Остальное проверяют тесты прошлых шагов: `logtools.py` с шестью строками реэкспорта из
  `devkit.logs`, `devkit/__init__.py` (докстрока), `devkit/__main__.py` с подкомандами
  `levels`, `services` и `top`; `devkit/report.py` с первой строкой `# pyright: strict`;
  `devkit/api.py` с `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` и
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`; `devkit/aio.py` с
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` и
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`;
  `devkit/helpers.py` с
  `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]`
  и `@contextmanager def timed(label: str) -> Generator[None]`;
  `devkit/toolspec.py` с `class ToolError(Exception)`,
  `tool_schema(func: Callable[..., object]) -> dict[str, object]` и `class ToolRegistry`.
- Появляется: файл `pyproject.toml` с таблицами `[project]`, `[project.scripts]` и
  `[tool.devkit.server]` (содержимое выше); в `devkit/server.py` - `def main() -> None`,
  `@server.tool() def service_summary(text: str) -> dict[str, dict[str, int]]`,
  `@server.tool() def top_services(text: str, level: str, limit: int = 3) -> list[str]` и
  `@server.tool() def repo_summary(repos_json: str) -> dict[str, int]`. В `structuredContent`
  ответа `top_services` приходит как `{"result": [...]}`, а три других инструмента - как
  обычные JSON-объекты.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-devkit-final --scaffold`
  даёт заготовку только с заглушками и не трогает твои файлы. `start` добавит только новый
  `pyproject.toml`, в нём пока одна таблица `[project]`; твой `devkit/server.py` и остальные
  файлы останутся как есть.
