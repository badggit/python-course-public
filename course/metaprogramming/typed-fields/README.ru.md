# Типизированные поля

Помощник будет присылать записи для devkit, и тип каждого поля нужно проверять сразу при
записи, а не через три функции. Это маленькая модель в духе ORM: поля - дескрипторы, а каждый
подкласс модели сам попадает в реестр.

## Задача

В файле `solution.py` напиши:

- `class Field` - дескриптор поля:
  - `Field(kind)` хранит тип в `field.kind`, а имя атрибута, которое дал класс, в `field.name`;
  - запись `obj.attr = value` проверяет `isinstance(value, kind)` и бросает `TypeError`, если
    тип не тот. `bool` подходит только к `Field(bool)`: `True` не годится для `Field(int)` и
    `Field(float)`. `int` не годится для `Field(float)`, как и любой другой тип;
  - значение хранится в самом объекте: `vars(obj)` после записи содержит его под именем поля;
  - чтение через объект даёт значение, чтение через класс, `Repo.stars`, - сам объект `Field`;
- `class Model` - база для моделей:
  - `class Repo(Model, table="repos")` вписывает `Repo` в реестр под именем `repos`. Без
    `table` имя - имя класса в нижнем регистре: `class Service(Model)` даёт `service`. Второй
    класс с тем же именем таблицы бросает `ValueError`, а первый остаётся в реестре;
  - `Repo.fields` - кортеж имён полей `Field` из тела класса в порядке объявления;
  - поле не может называться как атрибут самого `Model`, например `fields` или `as_dict`: такой
    подкласс бросает `ValueError` и в реестр не попадает. Служебное имя вроде `__qualname__`
    Python отклоняет сам, с `TypeError`, ещё до `__init_subclass__`;
  - `Field`, у которого уже есть имя, нельзя привязать под другим именем: `a = b = Field(int)` или
    поле другого класса под новым именем бросают `ValueError` в `__set_name__`, и такой подкласс
    тоже не попадает в реестр. Под тем же именем повторная привязка разрешена;
  - `Repo(name="devkit", stars=5)` принимает только именованные аргументы, ровно по одному на
    каждое поле. Лишний или пропущенный аргумент бросает `TypeError`;
  - `repo.as_dict()` возвращает словарь, где ключ - имя поля, а значение - его значение, в
    порядке `fields`;
- `model_for(table: str) -> type[Model]` возвращает модель из реестра или бросает `KeyError`.

```python
class Repo(Model, table="repos"):
    name = Field(str)
    stars = Field(int)


repo = Repo(name="devkit", stars=5)
try:
    repo.stars = True
except TypeError:
    print("refused")
print(vars(repo))  # {'name': 'devkit', 'stars': 5}
print(model_for("repos") is Repo)  # True
```

## Как проверить

```sh
uv run pycourse start typed-fields
uv run pycourse check typed-fields
uv run pycourse hint typed-fields
```

`start` создаёт `work/typed-fields/solution.py` с заглушками.
