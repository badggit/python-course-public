# Порядок версий

Это продолжение мини-редактора из урока про `@dataclass`: тот же `Version`, но теперь класс
пишешь ты, а тесты проверяют сравнения и плохие строки версий.

## Задача

В файле `solution.py` напиши:

- `@dataclass(order=True) class Version` с полями `major: int`, `minor: int` и `patch: int` в этом
  порядке. Версии сравниваются по числам: `1.10.0` больше `1.9.3`, а `0.9.0` меньше `0.10.0`;
- функцию `parse_version(text: str) -> Version`, которая разбирает строку вида
  `MAJOR.MINOR.PATCH`.

Правила разбора:

- Пробельные символы по краям строки не важны: строку сначала очищают `strip()`.
- Частей ровно три, через точку. Каждая часть - от одной до девяти цифр `0-9`. Ведущие нули
  допустимы: `1.02.0` даёт `Version(1, 2, 0)`.
- Любая другая строка - `ValueError`: `1.2`, `1.2.3.4`, `1..0`, `v1.2.3`, `1.-2.0`, `1. 2.0`,
  `1.1234567890.0` (десять цифр).
  `int()` сам принимает `"+2"`, `" 2"` и `"1_0"`, поэтому одной проверки через `int()` мало.

```python
parse_version("1.10.0")
# Version(major=1, minor=10, patch=0)
sorted([parse_version("1.10.0"), parse_version("1.2.0")])
# [Version(major=1, minor=2, patch=0), Version(major=1, minor=10, patch=0)]
parse_version("1.2")
# ValueError
```

Не сравнивай строки версий: строки сравниваются посимвольно, и `"1.10.0"` окажется меньше
`"1.2.0"`. Свой `__lt__` с `order=True` не нужен: dataclass сам пишет все четыре сравнения, а
класс, где `__lt__` уже есть, отвергнет с `TypeError`.

## Как проверить

```sh
uv run pycourse start version-ordering
uv run pycourse check version-ordering
uv run pycourse hint version-ordering
```

`start` создаёт `work/version-ordering/solution.py` с заглушкой. Строка `raise NotImplementedError` в
ней прерывает вызов незаконченной функции; это не `NotImplemented` из методов сравнения. Замени
эту строку своей реализацией.
