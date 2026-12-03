# Босс: клиент API

Список репозиториев теперь отдаёт внутренний API, а не файл, и ответ 404 не должен сойти за
успех.

Это восьмой шаг проекта `devkit`: модуль `devkit/api.py` ходит в API через `urllib.request` и
превращает любой сбой запроса в одну понятную ошибку `ApiError`.

## Задача

Структура `work/devkit/` после этого шага:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    api.py
    cli.py
    logs.py
    report.py
    repos.py
```

Файлы шагов 1-7 остаются как были. Новый файл `devkit/api.py` содержит:

- `class ApiError(Exception)` - запрос не дал пригодного ответа JSON;
- `fetch_json(url: str, timeout: float) -> object` - отправляет запрос `GET` через `urllib.request` с
  заголовком `Accept: application/json` и возвращает разобранное тело JSON (`dict`, `list` или
  другое значение JSON). Тело разбирается через `json.loads` как есть: он сам узнаёт UTF-8,
  UTF-16 и UTF-32. Тесты шлют JSON в UTF-8, кроме `/utf-16` (UTF-16 с BOM), поэтому решение с
  `body.decode("utf-8")` перед `json.loads` на этом ответе ломается: отдай `json.loads` сами
  байты. Значения вроде `NaN` отдельно не проверяются. `timeout` - не срок на весь запрос: `urllib` ограничивает им каждое блокирующее действие с сокетом (соединение, каждое
  чтение), поэтому сервер, который шлёт тело частями с паузами короче `timeout`, может растянуть
  запрос дольше `timeout`. `ApiError` всегда бросается через `raise ... from None`: исходная
  ошибка остаётся в `__context__`, и код может её прочитать, но traceback её не печатает, потому
  что текст ошибки `urllib` может повторять весь адрес. Например, редирект на схему, по которой
  `urllib` не идёт (`Location: gopher://...?token=...`), даёт `HTTPError` 302, в тексте которой
  весь `Location` вместе со строкой запроса. Тесты ждут, что `__cause__` равно `None`, и
  проверяют тип в `__context__`:

  | Когда | Что лежит в `__context__` |
  |-------|-------------------------|
  | статус ответа 400 или больше, или редирект на схему не из `http`, `https` и `ftp` (`/redirect-gopher`, `/redirect-file`: `urllib` отказывается по нему идти с кодом 302); в сообщении код статуса отдельным словом, например `GET http://127.0.0.1:8000/missing failed with HTTP 404`, и нет текста `HTTPError` | `urllib.error.HTTPError` |
  | тело не JSON | `json.JSONDecodeError` (это `ValueError`) |
  | целое число в теле длиннее 4300 цифр: `json.loads` переводит такое число через `int`, и `json.loads(b"1" * 4301)` по умолчанию бросает простой `ValueError`, а не `json.JSONDecodeError`, поэтому разбор ловит весь `ValueError`. Дробное число этот предел не задевает: `json.loads("1." + "2" * 4301)` разбирается во `float` без ошибки | `ValueError` |
  | тело не декодируется, например байт `0xFF` внутри строки ответа `/bad-bytes` | `UnicodeDecodeError` (это `ValueError`) |
  | слишком глубокая вложенность, например `b"[" * 200000` | `RecursionError`; это не `ValueError`, поэтому разбор ловит `(ValueError, RecursionError)` |
  | соединение оборвалось раньше, чем пришло всё тело из `Content-Length` | `http.client.IncompleteRead` (подкласс `http.client.HTTPException`, но не `OSError`) |
  | соединения нет (никто не слушает порт) или сервер молчит дольше `timeout` | `OSError` (`URLError`, `TimeoutError`) |
  | адрес не разбирается: `urllib.parse.urlsplit("file://[")`, или в имени хоста есть символ, который после NFKC-нормализации даёт `/`, `?`, `#`, `@` или `:`, например U+2100 (он становится `a/c`). Текст такой `ValueError` повторяет весь `netloc` вместе с `user:password@`, поэтому в сообщении `ApiError` нет текста исходной ошибки: ни сообщение, ни traceback не показывают пароль | тип не проверяется (в эталоне `ValueError`) |
  | редирект на такой адрес (`Location: http://[`): ошибка приходит уже внутри `opener.open`, так что `try` вокруг запроса тоже ловит `ValueError` | `ValueError` |
  | плохой порт (`http://127.0.0.1:oops/repos`): `urlsplit` сам порт не проверяет, а чтение `urlsplit(url).port` бросает ошибку ещё до запроса, чтобы такой адрес не ушёл в прокси | тип не проверяется (в эталоне `ValueError`) |
  | путь или строка запроса после `?` с символами не ASCII без процентного кодирования, например `/путь` или неразрывный пробел U+00A0 в конце (urllib молча срезает его и отправил бы `GET /repos`): `fetch_json` ещё до запроса кодирует их через `.encode("ascii")` | `UnicodeEncodeError` |
  | пробел или управляющий символ в пути, например `http://127.0.0.1:8000/a b?token=x`: `http.client` бросает `http.client.InvalidURL`, а её текст повторяет весь адрес вместе со строкой запроса, поэтому в сообщении `ApiError` нет текста исходной ошибки: ни сообщение, ни traceback не показывают строку запроса | тип не проверяется (в эталоне `http.client.InvalidURL`) |
  | табуляция `\t` или перевод строки `\n`, `\r` в адресе до `#`, в том числе вместе с фрагментом, например `/re\tpos#f`: `urlsplit` и `urldefrag` молча удаляют эти символы и отправили бы `GET /repos`, поэтому `fetch_json` ещё до запроса ищет их в `url.partition("#")[0]` | тип не проверяется (в эталоне `ValueError`) |
  | адрес не `http` и не `https`, например `file:` | нет исходной ошибки |

  Проверка схемы нужна, потому что `urllib` умеет читать и локальные файлы, а клиенту API это
  не нужно. Она относится к переданному адресу: перенаправления `urllib` обрабатывает сам, и их
  адреса эта проверка не видит. Схема проверяется сразу после `urlsplit`, раньше порта, пути и
  строки запроса, поэтому `fetch_json("file:///путь", 1.0)` даёт `ApiError` без исходной ошибки.
  Фрагмент после `#` серверу не нужен: `fetch_json` отрезает его
  через `urllib.parse.urldefrag(url).url` и открывает адрес без него, поэтому
  `http://127.0.0.1:PORT/repos#путь` работает как `/repos`, в том числе через прокси из
  `http_proxy` (прокси получает в строке запроса весь адрес);
- `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]` - вызывает
  `fetch_json(f"{base_url}/repos", timeout)` (косые черты в конце `base_url` отбрасываются)
  и строит `Repo` из каждой записи через `Repo.from_dict` из `devkit/repos.py`, в порядке
  ответа. Если ответ не объект с ключом `"repos"`, значение которого - список объектов, бросается
  `ApiError`; форма проверяется для всего списка до первой записи, так что `[{}, 1]` и `[1, {}]`
  оба дают `ApiError`. Запись с неверными полями даёт `ValueError` из `Repo.from_dict` как есть. Имена
  репозиториев уникальны по тому же правилу, что и в `load_repos` шага 6: второй репозиторий с
  тем же `name` даёт `ValueError` со словом `name`.
  `fetch_repos` вызывает функцию `fetch_json` этого модуля: тест подменяет её, чтобы проверить
  ответы без списка `repos`.

Ответ `/repos` - тот же JSON, что и файл репозиториев шага 6:

```json
{
  "repos": [
    {
      "name": "log-shipper",
      "language": "Python",
      "stars": 42,
      "archived": false,
      "topics": ["logs", "cli"]
    }
  ]
}
```

## Как проверить

```sh
uv run pycourse start boss-api-client
uv run pycourse check boss-api-client
uv run pycourse hint boss-api-client
```

Тесты запускают локальный сервер `http.server` на `127.0.0.1` со свободным портом и передают его
адрес `http://127.0.0.1:PORT`. На время тестов `no_proxy` и `NO_PROXY` равны `*`, так что
прокси из твоего окружения не получает ни одного запроса; одна проверка убирает их и сама делает
тестовый сервер прокси для адреса с фрагментом и для адреса с плохим портом (до прокси он
доходить не должен). Сервер отвечает на пути (через прокси берётся путь из полного
адреса):

| Путь | Статус | Content-Type | Тело |
|------|--------|--------------|------|
| `/repos` | 200 | `application/json` | JSON репозиториев |
| `/missing` | 404 | `application/json` | `{"error": "not found"}` |
| `/broken` | 200 | `text/plain` | `not json` |
| `/bad-bytes` | 200 | `application/json` | `{"note": "` + байт `0xFF` + `"}` |
| `/list` | 200 | `application/json` | `[1, "два"]` |
| `/null` | 200 | `application/json` | `null` |
| `/utf-16` | 200 | `application/json` | `{"язык": "Python"}` в UTF-16 с BOM |
| `/truncated` | 200 | `application/json` | `{"repos": [` при `Content-Length` на 20 байт больше, потом соединение закрывается |
| `/redirect-bad` | 302 | - | пустое, `Location: http://[` |
| `/redirect-gopher` | 302 | - | пустое, `Location: gopher://user:...@127.0.0.1/x?token=...` |
| `/redirect-file` | 302 | - | пустое, `Location: file:///repos.json?token=...` |
| `/slow` | 200 | `application/json` | `{"ok": true}` через 2 с |

Тест таймаута вызывает `/slow` с `timeout=0.5`, проверяет, что соединение открыто именно с этим
таймаутом, и ждёт `ApiError`, в цепочке которого (`__context__` или
`URLError.reason`) есть `TimeoutError`. Тесты этих двух редиректов проверяют, что пароля и
значения `token` нет в `traceback.format_exception` от `ApiError`.
Данные для `/repos` лежат в `tests/data/repos.json` упражнения. Проверки прошлых шагов
`uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline`, `uv run pycourse check boss-devkit-package`,
`uv run pycourse check boss-devkit-cli`, `uv run pycourse check boss-repo-models` и
`uv run pycourse check boss-typed-devkit` тоже должны проходить.

## Переход с прошлого шага

- Остаётся: `logtools.py` с шестью строками реэкспорта из `devkit.logs`, `devkit/__init__.py`
  (докстрока), `devkit/logs.py`, `devkit/cli.py` и `devkit/__main__.py` с подкомандами
  `levels`, `services` и `top`; `devkit/repos.py` с `@dataclass(frozen=True) class Repo` и
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` и
  `summarize_repos`; `devkit/report.py` с первой строкой `# pyright: strict`.
- Появляется: файл `devkit/api.py` с `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` и
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-api-client --scaffold` даёт
  заготовку только с заглушками и не трогает твои файлы. `start` добавит только новый
  `devkit/api.py` с заглушками, остальные твои файлы останутся как есть.
