# Новый список по умолчанию

Это продолжение мини-редактора из урока про изменяемые значения по умолчанию: та же функция, но
теперь её проверяют тесты набора.

## Задача

В файле `solution.py` напиши функцию `add_tag(tag: str, tags: list[str] | None = None) -> list[str]`.

- Если список `tags` передан, функция добавляет `tag` в его конец и возвращает этот же список, а
  не копию. Пустой переданный список тоже дополняется на месте.
- Если `tags` не передан или равен `None`, функция возвращает новый список из одного `tag`.
  Каждый такой вызов получает свой список: теги прошлых вызовов в нём не появляются.

`a is b` проверяет, указывают ли оба имени на один и тот же объект.

```python
add_tag("api")
# ['api']
add_tag("db")
# ['db']
tags = ["api"]
add_tag("db", tags) is tags
# True
```

## Как проверить

```sh
uv run pycourse start fresh-default-list
uv run pycourse check fresh-default-list
uv run pycourse hint fresh-default-list
```

`start` создаёт `work/fresh-default-list/solution.py` с заглушкой.
