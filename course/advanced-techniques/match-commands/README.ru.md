# Команды через match

Это продолжение мини-редактора из урока про `match`: та же функция `describe`, но команд больше,
и тесты набора проверяют порядок образцов.

## Задача

В файле `solution.py` напиши `describe(command: list[str]) -> str`. Команда - список слов, как
после `split()`. Выбор ответа делай через `match`:

- `[]` - `"empty command"`;
- `["status"]` - `"show status"`;
- `["restart", SERVICE]` - `"restart SERVICE"`;
- ровно три слова `["deploy", SERVICE, "--force"]` - `"force deploy SERVICE"`;
- любая другая команда `deploy` хотя бы с `SERVICE` - `"deploy SERVICE"`: `["deploy", SERVICE]`
  и `deploy` с любыми словами после `SERVICE`, кроме ровно одного `--force`. Например,
  `["deploy", "api", "--force", "--dry-run"]` - это `"deploy api"`;
- любой другой непустой список - `"unknown command: NAME"`, где `NAME` - первое слово. Это и
  известные слова с неверным числом аргументов, например `["status", "api"]` или `["restart"]`.

Порядок `case` важен: общий образец выше частного перекрывает его.

Функция не меняет переданный список.

```python
describe(["restart", "api"])
# 'restart api'
describe(["deploy", "api", "--force"])
# 'force deploy api'
describe(["deploy", "api", "--dry-run"])
# 'deploy api'
describe(["rollback", "api"])
# 'unknown command: rollback'
```

## Как проверить

```sh
uv run pycourse start match-commands
uv run pycourse check match-commands
uv run pycourse hint match-commands
```

`start` создаёт `work/match-commands/solution.py` с заглушкой.
