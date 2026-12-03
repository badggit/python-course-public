# Босс: параллельная загрузка

Опрашивать сервисы по одному слишком долго, а запросить все сразу - значит положить API.
Загружай параллельно, но не больше заданного числа запросов за раз.

Это девятый шаг проекта `devkit`: модуль `devkit/aio.py` запускает много вызовов `fetch_json`
шага 8 через `asyncio`, держит предел одновременных запросов и останавливает очередь после первой
ошибки.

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
    logs.py
    report.py
    repos.py
```

Файлы шагов 1-8 остаются как были. Новый файл `devkit/aio.py` делает `import asyncio` и
`from devkit.api import ApiError, fetch_json` и содержит:

- `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` -
  загружает каждый адрес из `urls` через `fetch_json(url, timeout)` и возвращает список ответов
  в порядке `urls`, а не в порядке готовности. Повторённый адрес загружается ещё раз: каждый
  элемент `urls` - свой запрос и свой элемент результата. Правила:
  - каждый запрос делается ровно так: `await asyncio.to_thread(fetch_json, url, timeout)`.
    `fetch_json` блокирует поток, поэтому она работает в потоке пула, а цикл событий свободен.
    Оба имени ищутся в момент вызова: `asyncio.to_thread` - атрибут модуля `asyncio`, а
    `fetch_json` - имя модуля `devkit/aio.py`. Тесты подменяют оба, поэтому не пиши
    `from asyncio import to_thread`, не сохраняй функции заранее в аргументе по умолчанию или
    замыкании и не уходи в поток другим путём (`loop.run_in_executor`).
    Внутри корутин не должно быть блокирующих вызовов (`time.sleep`, `threading.Semaphore`
    с `acquire()`, прямой вызов `fetch_json`): такой вызов останавливает весь цикл событий:
    другие задачи стоят, а таймауты `asyncio` не срабатывают вовремя. Один из способов ограничить число
    одновременных запросов - `asyncio.Semaphore(limit)`;
  - одновременно идёт не больше `limit` запросов;
  - запросы стартуют в порядке `urls`: когда освобождается место, его получает следующий адрес
    списка, который ещё не стартовал, и сразу делает `await asyncio.to_thread(...)`. Старт -
    это вход в тело корутины `asyncio.to_thread` в цикле событий, когда её ждут через `await`.
    Сам вызов `asyncio.to_thread(...)` только создаёт объект корутины и ничего не запускает; в
    JS вызов async-функции сразу выполняет её тело до первого `await`. В каком порядке потоки
    потом дойдут до сервера, решает планировщик потоков, и это не проверяется;
  - первая ошибка - это первая `ApiError`, которая пришла в цикл событий из
    `asyncio.to_thread` (первая по времени возврата в цикл, а не по месту в `urls` и не по
    порядку событий внутри потоков). `fetch_all` бросает её как есть:
    тот же объект (и того же класса, если это подкласс `ApiError`), не новый, не обёрнутый
    и не внутри `ExceptionGroup`. Его
    `__cause__` и `__context__` остаются такими, какими их задала `fetch_json`: для ответа 404
    `__context__` - это `urllib.error.HTTPError` (`__cause__` равно `None`, ведь `fetch_json`
    бросает `raise ... from None`), а у отказа по схеме адреса (`file:` или `ftp:`) оба `None`.
    Одно исключение: если бросить эту ошибку прямо внутри `except*`, Python запишет в её
    `__context__` саму группу, и `HTTPError` оттуда пропадёт. Тесты это принимают, ведь
    traceback из-за `from None` остаётся чистым, но лучше запомнить ошибку и бросить её
    после всего `try`.
    После первой ошибки ни один запрос из очереди больше не стартует. Уже запущенные в
    потоках запросы не прерываются (отмена корутины, которая ждёт `asyncio.to_thread`, не
    останавливает сам поток) и заканчиваются сами или падают на своём `timeout`;
  - `limit` меньше 1 бросает `ValueError` до любого запроса, в том числе для пустого списка
    `urls`;
  - `timeout` - не срок на весь запрос, а предел для каждого блокирующего действия с сокетом
    (соединение, каждое чтение), как в шаге 8. Сервер, который шлёт тело частями с паузами
    короче `timeout`, может растянуть запрос дольше `timeout`;
- `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` - обычная
  функция (не `async def`) для синхронного кода: возвращает
  `asyncio.run(fetch_all(urls, limit=limit, timeout=timeout))`, то есть передаёт аргументы в
  `fetch_all` модуля и возвращает её список как есть (тесты подменяют `fetch_all`, поэтому
  не повторяй её работу здесь своим циклом по `fetch_json`). Каждый вызов создаёт свой цикл
  событий, поэтому её нельзя звать изнутри уже работающего цикла: `asyncio.run` тогда бросает
  `RuntimeError`.

## Как проверить

```sh
uv run pycourse start boss-async-fetch
uv run pycourse check boss-async-fetch
uv run pycourse hint boss-async-fetch
```

Тесты проверяют порядок стартов и число одновременных вызовов. Ограничения по времени нужны
только, чтобы поймать зависание. Часть проверок идёт через настоящий `fetch_json` к
локальному серверу `http.server` на `127.0.0.1` со свободным портом; на время тестов `no_proxy`
и `NO_PROXY` равны `*`. Сервер считает запросы, которые сейчас в работе, и отвечает на пути:

| Путь | Статус | Content-Type | Тело |
|------|--------|--------------|------|
| `/item/N` | 200 | `application/json` | `{"item": N}` |
| `/missing` | 404 | `application/json` | `{"error": "not found"}` |
| `/null` | 200 | `application/json` | `null` |
| `/false` | 200 | `application/json` | `false` |
| `/zero` | 200 | `application/json` | `0` |

В проверке ошибки сервер держит каждый `/item/N`, пока не отдаст ответ 404 для `/missing`, а
потом отвечает на `/item/N` тоже кодом 404. Другие проверки подменяют `aio.fetch_json`
поддельной функцией, которая ждёт сигнала теста, и оборачивают `asyncio.to_thread`: обёртка
записывает адрес каждого старта и считает вызовы, которые ещё не закончились. Так тест видит
порядок стартов и число запросов в работе без гонки по времени.

Проверки прошлых шагов `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit` и
`uv run pycourse check boss-api-client` тоже должны проходить.

## Переход с прошлого шага

- Остаётся: `logtools.py` с шестью строками реэкспорта из `devkit.logs`, `devkit/__init__.py`
  (докстрока), `devkit/logs.py`, `devkit/cli.py` и `devkit/__main__.py` с подкомандами
  `levels`, `services` и `top`; `devkit/repos.py` с `@dataclass(frozen=True) class Repo` и
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` и
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/report.py` с первой
  строкой `# pyright: strict`; `devkit/api.py` с `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` (тесты этого шага вызывают её через
  `fetch_all` и `fetch_all_sync` и ждут `ApiError` с `urllib.error.HTTPError` в `__context__`
  для ответа 404 или группу из `except*`, как сказано выше, а ещё подменяют её функцией, которая бросает готовый объект `ApiError`) и `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`.
- Появляется: файл `devkit/aio.py` с `import asyncio`,
  `from devkit.api import ApiError, fetch_json`,
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` и
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-async-fetch --scaffold` даёт
  заготовку только с заглушками и не трогает твои файлы. `start` добавит только новый
  `devkit/aio.py` с заглушками, остальные твои файлы останутся как есть.
