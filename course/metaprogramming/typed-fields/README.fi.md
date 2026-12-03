# Tyypitetyt kentät

Avustaja lähettää devkitille tietueita, ja jokaisen kentän tyyppi pitää tarkistaa heti
kirjoitettaessa eikä kolmen funktion päästä. Tämä on pieni ORM-henkinen malli: kentät ovat
deskriptoreita, ja jokainen mallin aliluokka päätyy itse rekisteriin.

## Tehtävä

Kirjoita tiedostoon `solution.py`:

- `class Field` - kentän deskriptori:
  - `Field(kind)` tallentaa tyypin kenttään `field.kind` ja luokan antaman attribuutin nimen
    kenttään `field.name`;
  - kirjoitus `obj.attr = value` tarkistaa `isinstance(value, kind)` ja nostaa `TypeError`, jos
    tyyppi on väärä. `bool` sopii vain kenttään `Field(bool)`: `True` ei kelpaa kenttiin `Field(int)` ja
    `Field(float)`. `int` ei kelpaa kenttään `Field(float)`, kuten ei mikään muukaan tyyppi;
  - arvo tallennetaan itse olioon: kirjoituksen jälkeen `vars(obj)` sisältää sen kentän nimellä;
  - lukeminen olion kautta antaa arvon, lukeminen luokan kautta, `Repo.stars`, antaa itse `Field`-olion;
- `class Model` - mallien kantaluokka:
  - `class Repo(Model, table="repos")` kirjaa luokan `Repo` rekisteriin nimellä `repos`. Ilman
    argumenttia `table` nimi on luokan nimi pienillä kirjaimilla: `class Service(Model)` antaa `service`. Toinen
    luokka samalla taulun nimellä nostaa `ValueError`, ja ensimmäinen jää rekisteriin;
  - `Repo.fields` - luokan rungon `Field`-kenttien nimet monikkona määrittelyjärjestyksessä;
  - kenttä ei voi olla nimeltään sama kuin `Model`-luokan oma attribuutti, esimerkiksi `fields` tai
    `as_dict`: tällainen aliluokka nostaa `ValueError`-poikkeuksen eikä päädy rekisteriin.
    Erikoisnimen kuten `__qualname__` Python hylkää itse, `TypeError`-poikkeuksella, jo ennen
    `__init_subclass__`-kutsua;
  - `Field`-oliota, jolla on jo nimi, ei voi sitoa toisella nimellä: `a = b = Field(int)` tai toisen
    luokan kenttä uudella nimellä nostaa `ValueError`-poikkeuksen metodissa `__set_name__`, eikä
    sellainenkaan aliluokka päädy rekisteriin. Uudelleensidonta samalla nimellä on sallittu;
  - `Repo(name="devkit", stars=5)` ottaa vain nimettyjä argumentteja, tasan yhden kutakin
    kenttää kohti. Ylimääräinen tai puuttuva argumentti nostaa `TypeError`;
  - `repo.as_dict()` palauttaa sanakirjan, jossa avain on kentän nimi ja arvo sen arvo,
    järjestyksessä `fields`;
- `model_for(table: str) -> type[Model]` palauttaa mallin rekisteristä tai nostaa `KeyError`.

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

## Miten tarkistat

```sh
uv run pycourse start typed-fields
uv run pycourse check typed-fields
uv run pycourse hint typed-fields
```

`start` luo tiedoston `work/typed-fields/solution.py`, jossa on tynkiä.
