# Ensimmäinen alkio tai None

Lyhyt tehtävä geneeristen tyyppien oppitunnilta: funktio käsittelee jonoa, jonka alkiot voivat
olla mitä tyyppiä tahansa, ja tuloksen tyyppi seuraa alkioiden tyyppiä.

## Tehtävä

Kirjoita tiedostoon `solution.py` funktio

```python
def first_or_none[T](items: Sequence[T]) -> T | None:
```

jossa `Sequence` on tuotu moduulista `collections.abc` (se on jo aloitustiedostossa).

- Ei-tyhjälle jonolle funktio palauttaa sen ensimmäisen alkion `items[0]`.
- Tyhjälle jonolle se palauttaa `None` eikä nosta virhettä `IndexError`.
- Testit antavat listan, monikon, merkkijonon ja `range`-olion: ne kaikki ovat `Sequence`.
  Merkkijono on merkkiensä jono, joten merkkijonolle `"api"` tulos on `"a"`.
- Ensimmäinen alkio palautetaan, vaikka se olisi epätosi: `0` tai tyhjä merkkijono.

```python
first_or_none(["api", "billing"])
# 'api'
first_or_none([])
# None
first_or_none([0, 1])
# 0
```

Testi tarkistaa myös, että funktio on määritelty nimenomaan geneerisenä: sillä on yksi
tyyppiparametri `T`, ja paluutyyppi on `T | None`.

## Miten tarkistat

```sh
uv run pycourse start generic-first
uv run pycourse check generic-first
uv run pycourse hint generic-first
```

`start` luo tiedoston `work/generic-first/solution.py` tyngällä.
