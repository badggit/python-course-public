# Босс: реестр инструментов

Скоро командный AI-помощник будет вызывать функции `devkit` сам. Ему нужно описание каждого
инструмента: имя, назначение и аргументы с типами. А `devkit` должен отказывать, если помощник
прислал не те аргументы, ещё до вызова функции.

Это одиннадцатый шаг проекта `devkit`: модуль `devkit/toolspec.py` с реестром инструментов. Он
читает подпись и аннотации функции, строит по ним описание в духе JSON Schema и проверяет
аргументы вызова. Так же устроены MCP SDK и другие фреймворки, с которыми ты встретишься в
следующем модуле.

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
    toolspec.py
```

Файлы шагов 1-10 остаются как были. Новый файл `devkit/toolspec.py` содержит:

- `class ToolError(Exception)` - ошибка вызова: неизвестное имя инструмента или аргументы,
  которые ему не подходят. Это свой класс, не подкласс `TypeError`;
- `json_schema(annotation: object) -> dict[str, object]` - схема одной аннотации:
  `str` - `{"type": "string"}`, `bool` - `{"type": "boolean"}`, `int` - `{"type": "integer"}`,
  `float` - `{"type": "number"}`, `list[X]` - `{"type": "array", "items": ...}`, где в `items`
  лежит схема `X`, в том числе для вложенного `list[list[int]]`. Любая другая аннотация, например `dict[str, int]`,
  `str | None` или `list[int, str]`, бросает `TypeError`;
- `tool_schema(func: Callable[..., object]) -> dict[str, object]` - описание функции, словарь с
  ключами в таком порядке:
  - `"name"` - `func.__name__`;
  - `"description"` - докстрока без общего отступа, как её даёт `inspect.getdoc(func)`, или
    `""`, если докстроки нет;
  - `"inputSchema"` - `{"type": "object", "properties": {...}, "required": [...]}`. В
    `properties` каждый параметр в порядке подписи получает `json_schema` своей аннотации, а
    параметр со значением по умолчанию ещё и ключ `"default"` с этим значением. В `required` -
    имена параметров без значения по умолчанию, тоже в порядке подписи.

  Поддерживаются только параметры видов `POSITIONAL_OR_KEYWORD` и `KEYWORD_ONLY`: их можно
  передать по имени. Параметр без аннотации, с неподходящей аннотацией и параметр другого вида
  (`*args`, `**kwargs`, параметр до `/`) бросают `TypeError`. Аннотации читаются в момент
  вызова `tool_schema`, а не при `def`: аннотация может ссылаться на имя, которое появилось
  после определения функции. Читай подпись через
  `inspect.signature(func, annotation_format=Format.FORWARDREF)` (`Format` из `annotationlib`):
  имя, которого так и нет, тогда превращается в `ForwardRef`, и такой параметр тоже бросает
  `TypeError`, а не `NameError`. Аннотация результата (`-> ...`) не используется, и имя, которого
  нет, в ней ничего не ломает;
- `fits(annotation: object, value: object) -> bool` - подходит ли значение к поддерживаемой
  аннотации по правилам JSON: `bool` подходит только к `bool` (`True` в Python - `int`, но в JSON
  не число), `int` подходит и к `float` (в JSON один тип чисел), `list[X]` принимает только
  `list`, у которого каждый элемент подходит к `X`;
- `class ToolRegistry` - реестр инструментов:
  - `tool[F: Callable[..., object]](self, func: F) -> F` - декоратор `@registry.tool`. Сразу
    строит `tool_schema(func)`, поэтому плохая подпись бросает `TypeError` при регистрации, и
    тогда ничего не регистрируется. Второй инструмент с тем же `__name__` бросает `ValueError`,
    а первый остаётся. Возвращает саму `func`, функция вызывается как раньше.
    Запись `[F: Callable[..., object]]` - параметр типа с верхней границей: `F` может быть
    только вызываемым объектом, а один и тот же `F` у аргумента и результата сохраняет для
    pyright точную подпись декорируемой функции;
  - `schemas(self) -> list[dict[str, object]]` - описания всех инструментов в порядке
    регистрации. Каждый реестр хранит свои инструменты;
  - `call(self, name: str, arguments: Mapping[str, object]) -> object` - вызывает инструмент с
    именованными аргументами и возвращает его результат. Пропущенные необязательные аргументы
    получают значения по умолчанию. Неизвестное имя инструмента, пропущенный обязательный
    аргумент, лишний аргумент и значение, которое не подходит к аннотации по `fits`, бросают
    `ToolError`, и тогда инструмент не вызывается вовсе.

```python
registry = ToolRegistry()


@registry.tool
def rank_services(text: str, level: str, limit: int = 3) -> list[str]:
    """Rank the services by the number of records."""
    ...


registry.schemas()[0]["inputSchema"]
# {'type': 'object', 'properties': {'text': {'type': 'string'}, 'level': {'type': 'string'},
#  'limit': {'type': 'integer', 'default': 3}}, 'required': ['text', 'level']}
registry.call("rank_services", {"text": "", "level": "ERROR", "limit": "2"})
# ToolError
```

## Как проверить

```sh
uv run pycourse start boss-tool-registry
uv run pycourse check boss-tool-registry
uv run pycourse hint boss-tool-registry
```

Тесты регистрируют свои функции и метод объекта, сравнивают описания целиком, вместе с порядком
ключей, и строят описание настоящей `top_services` из `devkit/logs.py`. Для `call` тесты
передают инструменту, который записывает свои вызовы, и пропущенные, и лишние, и неверные по
типу аргументы и проверяют, что он ни разу не вызван.

Проверки прошлых шагов `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client`, `uv run pycourse check boss-async-fetch` и
`uv run pycourse check boss-devkit-helpers` тоже должны проходить.

## Переход с прошлого шага

- Остаётся: `devkit/logs.py` с
  `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]` - тесты
  этого шага строят её описание. Остальное проверяют тесты прошлых шагов: `logtools.py` с шестью строками
  реэкспорта из `devkit.logs`, `devkit/__init__.py` (докстрока), `devkit/cli.py` и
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
  и `@contextmanager def timed(label: str) -> Generator[None]`.
- Появляется: файл `devkit/toolspec.py` с `class ToolError(Exception)`,
  `json_schema(annotation: object) -> dict[str, object]`,
  `tool_schema(func: Callable[..., object]) -> dict[str, object]`,
  `fits(annotation: object, value: object) -> bool` и `class ToolRegistry` с методами
  `tool[F: Callable[..., object]](self, func: F) -> F`,
  `schemas(self) -> list[dict[str, object]]` и
  `call(self, name: str, arguments: Mapping[str, object]) -> object`.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-tool-registry --scaffold`
  даёт заготовку только с заглушками и не трогает твои файлы. `start` добавит только новый
  `devkit/toolspec.py` с заглушками, остальные твои файлы останутся как есть.
