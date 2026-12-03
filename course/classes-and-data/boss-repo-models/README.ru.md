# Босс: модели репозиториев

Команде нужна сводка не только по логам, но и по репозиториям: сколько живых проектов на каждом
языке.

Это шестой шаг проекта `devkit`: список репозиториев из JSON становится неизменяемыми объектами
`Repo`, и по ним считается сводка.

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
    repos.py
```

Файлы шагов 1-5 остаются как были. Новый файл `devkit/repos.py` содержит:

- `@dataclass(frozen=True) class Repo` с полями в этом порядке и без значений по умолчанию:
  `name: str`, `language: str`, `stars: int`, `archived: bool`, `topics: tuple[str, ...]`.
  Присваивание или удаление поля у готового объекта бросает `dataclasses.FrozenInstanceError`;
- `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo` - строит `Repo` из одного
  объекта JSON (подходит любой `Mapping`, не только `dict`) через `cls(...)`, поэтому
  `TaggedRepo.from_dict(...)` у подкласса `TaggedRepo` возвращает объект `TaggedRepo`. Проверяет
  поля:
  - `name` и `language` - непустые строки;
  - `stars` - целое число `>= 0`; `True` и `False` не подходят, хотя `bool` - подкласс `int`;
    `7.0` и `"7"` тоже не подходят;
  - `archived` - `bool` (`0` и `"false"` не подходят);
  - `topics` - список (`list`) строк, в `Repo` он становится `tuple` с теми же строками в том же
    порядке; строка, кортеж или список с не строкой не подходят;
  - лишние ключи игнорируются.

  Нет ключа или значение не проходит проверку поля - `ValueError`, в сообщении которого есть имя ключа
  отдельным словом, например `missing key 'stars'` или
  `key 'stars' must be an int >= 0`. Само значение в сообщение не вставляй: `repr` числа
  длиннее 4300 цифр (предел по умолчанию, его меняет `sys.set_int_max_str_digits` или
  `PYTHONINTMAXSTRDIGITS`, а `0` снимает) сам бросает `ValueError` без имени ключа (это про готовый `int`, переданный в `from_dict`; из файла при
  стандартном пределе такое число не приходит, см. `load_repos`; после
  `sys.set_int_max_str_digits(0)` `json.loads` вернёт его и оно дойдёт до `from_dict`). Точный текст не проверяется,
  только имя ключа;
- `@property is_active(self) -> bool` - `not self.archived`; это свойство, а не метод:
  `repo.is_active` без скобок даёт `True` или `False`;
- `load_repos(path: str | Path) -> list[Repo]` - читает JSON в UTF-8 и возвращает репозитории в
  порядке файла. Верхний уровень - объект с ключом `"repos"`, значение которого - список объектов
  репозиториев. Другая форма (список на верхнем уровне, нет ключа `"repos"`, элемент списка не
  объект) - `ValueError` со словом `repos` в сообщении; форма проверяется для всего списка до
  первой записи, так что `[{}, 1]` и `[1, {}]` оба дают эту ошибку; два репозитория с одним `name` -
  `ValueError` со словом `name`. Ошибки чтения файла (`OSError`) и разбора JSON
  (`json.JSONDecodeError`) проходят как есть. Целое больше 4300 цифр в файле до `from_dict` не
  доходит: `json.loads` по умолчанию сам отвергает его простым `ValueError` без слова `stars`;
- `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]` - число активных репозиториев на
  каждый язык. Ключи в алфавитном порядке (`sorted` по строке, с учётом регистра), значения -
  `int`. Язык, у которого все репозитории в архиве, в сводку не попадает. Подойдёт любой
  `Iterable`, в том числе генератор.

Формат файла:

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

Например, если в файле два активных репозитория на Python, один в архиве на Python, один в архиве
на Go и по одному активному на Rust и TypeScript, `summarize_repos(load_repos(path))` вернёт
`{"Python": 2, "Rust": 1, "TypeScript": 1}`.

## Как проверить

```sh
uv run pycourse start boss-repo-models
uv run pycourse check boss-repo-models
uv run pycourse hint boss-repo-models
```

Тесты загружают `work/devkit/devkit/repos.py` и вызывают его функции напрямую; пример данных лежит
в `tests/data/repos.json` упражнения. Проверки прошлых шагов `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package` и `uv run pycourse check boss-devkit-cli` тоже должны
проходить.

## Переход с прошлого шага

- Остаётся: `logtools.py` с шестью строками реэкспорта из `devkit.logs`, `devkit/__init__.py`
  (докстрока), `devkit/logs.py` с `LEVELS` и функциями шагов 1-3, `devkit/cli.py` с
  `class DevkitError(Exception)`, `read_log(path: str | Path) -> str` и
  `main(argv: list[str] | None = None) -> int`, `devkit/__main__.py` с
  `from devkit.cli import main as main` и `if __name__ == "__main__": raise SystemExit(main())`;
  подкоманды `levels FILE`, `services FILE` и `top FILE --level LEVEL [--limit N]` с прежним
  выводом и кодами выхода 0, 1 и 2.
- Появляется: файл `devkit/repos.py` с `@dataclass(frozen=True) class Repo` (поля `name: str`,
  `language: str`, `stars: int`, `archived: bool`, `topics: tuple[str, ...]`),
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `@property is_active(self) -> bool`, `load_repos(path: str | Path) -> list[Repo]` и
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`.
- Перенеси свой проект в `work/devkit/` сам; `pycourse start boss-repo-models --scaffold` даёт
  заготовку только с заглушками и не трогает твои файлы. `start` добавит только новый
  `devkit/repos.py` с заглушками, остальные твои файлы останутся как есть.
