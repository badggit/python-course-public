# Asetusvirheet

Tämä jatkaa omia poikkeuksia käsittelevän oppitunnin minieditoria: sama idea, mutta nyt portti
luetaan oikeasta tiedostosta, ja tiedosto voi puuttua.

## Tehtävä

Määrittele tiedostossa `solution.py` poikkeus `class ConfigError(Exception)` ja kirjoita funktio
`read_port(path: str) -> int`. Se lukee UTF-8-koodatun tekstimuotoisen asetustiedoston ja
palauttaa luvun ensimmäiseltä riviltä, joka on muotoa `port=NNNN`.

Asetustiedoston muoto:

```text
# Synthetic config of an invented service.
name=api
host=127.0.0.1
port=8080
```

- Rivien lopussa on `\n` tai `\r\n`. Tyhjämerkeillä rivin molemmissa päissä ei ole väliä: rivi
  siivotaan ensin `strip()`-kutsulla.
- Portti on ensimmäinen rivi, joka siivouksen jälkeen alkaa `port=`. Kaikki `port=` jälkeen on
  kokonaisluku. Muita rivejä ei jäsennetä.
- Tiedostoa ei voi lukea (sitä ei ole, se on kansio, oikeudet puuttuvat) tai se ei ole UTF-8:aa:
  `ConfigError`.
- Porttiriviä ei ole: `ConfigError`.
- `port=` jälkeen ei ole kokonaislukua, esimerkiksi `port=80a`: `ConfigError`.

Nosta jokainen `ConfigError`, joka syntyi vieraasta virheestä, muodossa `raise ConfigError(...) from
error`: testit tarkistavat, että alkuperäinen virhe on kentässä `__cause__`. Älä nappaa koko
`Exception`-luokkaa äläkä palauta virheen sijaan 0: skriptin, joka kutsuu `read_port`, pitää saada
tietää, että asetukset ovat huonot.

```python
read_port("app.conf")  # the config shown above
# 8080
read_port("missing.conf")
# ConfigError, __cause__ is a FileNotFoundError
```

## Miten tarkistat

```sh
uv run pycourse start config-errors
uv run pycourse check config-errors
uv run pycourse hint config-errors
```

`start` luo tiedoston `work/config-errors/solution.py`, jossa on tynkä. Esimerkkiasetukset
testejä varten ovat harjoituksen tiedostossa `tests/data/service.txt`.
