# Длины слов через gather

Это продолжение мини-редактора из урока про `asyncio.run` и `gather`: те же длины слов, но
теперь их проверяют тесты набора.

## Задача

В файле `solution.py` уже есть корутина `word_length(word: str) -> int`. Она возвращает длину
слова, а перед этим отдаёт ход циклу событий столько раз, сколько в слове букв, поэтому короткие
слова готовы раньше длинных. Не меняй её.

Напиши `async def gather_lengths(words: list[str]) -> list[int]`:

- для каждого слова из `words` вызывает `word_length` этого модуля и выполняет все вызовы вместе
  через `asyncio.gather`, а не по одному;
- возвращает список чисел, а не корутин: результат `gather` нужно дождаться через `await`;
- порядок результата - порядок `words`, а не порядок готовности;
- для пустого списка возвращает `[]`.

Тесты подменяют `word_length` своей версией, которая записывает начало и конец каждого вызова,
поэтому зови именно `word_length` по имени, а не копию её кода.

```python
asyncio.run(gather_lengths(["billing", "api", "auth"]))
# [7, 3, 4]
asyncio.run(gather_lengths([]))
# []
```

## Как проверить

```sh
uv run pycourse start gather-results
uv run pycourse check gather-results
uv run pycourse hint gather-results
```

`start` создаёт `work/gather-results/solution.py` с готовой `word_length` и заглушкой
`gather_lengths`.
