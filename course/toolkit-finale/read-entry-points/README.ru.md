# Точки входа из pyproject.toml

Это продолжение мини-редактора из урока про `pyproject.toml`: там ты читал список `tools`, а
здесь тем же приёмом читаешь команды проекта.

## Задача

В файле `solution.py` напиши функцию `read_entry_points(pyproject_text: str) -> dict[str, str]`.
Она получает текст `pyproject.toml`, разбирает его модулем `tomllib` и возвращает таблицу
`[project.scripts]` словарём: ключ - имя команды, значение - строка `"module:function"`, в порядке
файла.

```python
text = """
[project]
name = "devkit"

[project.scripts]
devkit = "devkit.cli:main"
devkit-server = "devkit.server:main"
"""

read_entry_points(text)
# {'devkit': 'devkit.cli:main', 'devkit-server': 'devkit.server:main'}
read_entry_points('[project]\nname = "devkit"\n')
# {}
```

- Проект без команд - обычный случай: если нет таблицы `[project.scripts]` или даже `[project]`,
  функция возвращает пустой словарь `{}`.
- Таблицу можно записать и строкой `scripts = { devkit = "devkit.cli:main" }` внутри `[project]`:
  для `tomllib` это та же таблица.
- Сломанный TOML - не проект без команд: ошибку `tomllib.TOMLDecodeError` не перехватывай.

## Как проверить

```sh
uv run pycourse start read-entry-points
uv run pycourse check read-entry-points
uv run pycourse hint read-entry-points
```

`start` создаёт `work/read-entry-points/solution.py` с заглушкой. Пример файла для тестов лежит в
`tests/data/pyproject.toml` упражнения: в нём есть ещё `[tool.devkit.server]`, его функция не
читает.
