# Блок `__main__`

Это продолжение мини-редактора из урока про `python -m`: тот же `greeting`, но теперь модуль
запускают настоящей командой, а тесты проверяют, что импорт модуля ничего не печатает.

## Задача

В файле `greet.py` напиши:

- функцию `greeting(name: str) -> str`, которая возвращает приветствие `Hello, NAME!`;
- запуск командой `python -m greet NAME` из папки упражнения: она печатает `greeting(NAME)` одной
  строкой и завершается с кодом 0.

```python
greeting("api")
# 'Hello, api!'
```

```sh
uv run pycourse start main-guard
cd work/main-guard
# write greet.py, then run it
uv run python -m greet api
```

```text
Hello, api!
```

Импорт модуля, например `import greet` в тесте или у коллеги, не должен ничего печатать. Команда
выполняется при прямом запуске: и `python -m greet api`, и `python greet.py api`.

## Как проверить

```sh
uv run pycourse start main-guard
uv run pycourse check main-guard
uv run pycourse hint main-guard
```

`start` создаёт `work/main-guard/greet.py` с заглушкой. Тесты загружают `greet.py` и запускают
`python -m greet` и `python greet.py` отдельным процессом из папки `work/main-guard/`.
