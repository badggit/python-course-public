# Ошибки конфига

Это продолжение мини-редактора из урока про свои исключения: та же идея, но теперь порт читается
из настоящего файла, и файла может не быть.

## Задача

В файле `solution.py` объяви исключение `class ConfigError(Exception)` и напиши функцию
`read_port(path: str) -> int`. Она читает текстовый файл конфига в UTF-8 и возвращает число из
первой строки вида `port=NNNN`.

Формат конфига:

```text
# Synthetic config of an invented service.
name=api
host=127.0.0.1
port=8080
```

- Строки кончаются на `\n` или `\r\n`. Пробельные символы по краям строки не важны: строку сначала
  очищают `strip()`.
- Порт - первая строка, которая после очистки начинается с `port=`. Всё после `port=` - целое
  число. Остальные строки не разбираются.
- Файл нельзя прочитать (его нет, это папка, нет прав) или он не в UTF-8: `ConfigError`.
- Строки с портом нет: `ConfigError`.
- После `port=` не целое число, например `port=80a`: `ConfigError`.

Каждый `ConfigError`, который вырос из чужой ошибки, бросай через `raise ConfigError(...) from
error`: тесты проверяют, что исходная ошибка лежит в `__cause__`. Не лови `Exception` целиком и
не возвращай вместо ошибки 0: скрипт, который вызывает `read_port`, должен узнать, что конфиг
плохой.

```python
read_port("app.conf")  # the config shown above
# 8080
read_port("missing.conf")
# ConfigError, __cause__ is a FileNotFoundError
```

## Как проверить

```sh
uv run pycourse start config-errors
uv run pycourse check config-errors
uv run pycourse hint config-errors
```

`start` создаёт `work/config-errors/solution.py` с заглушкой. Пример конфига для тестов лежит в
`tests/data/service.txt` упражнения.
