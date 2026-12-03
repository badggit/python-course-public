# Uusi oletuslista

Tämä jatkaa muuttuvia oletusarvoja käsittelevän oppitunnin minieditoria: sama funktio, mutta nyt
sen tarkistavat paketin testit.

## Tehtävä

Kirjoita tiedostoon `solution.py` funktio `add_tag(tag: str, tags: list[str] | None = None) -> list[str]`.

- Jos lista `tags` annetaan, funktio lisää arvon `tag` sen loppuun ja palauttaa saman listan, ei
  kopiota. Myös annettua tyhjää listaa täydennetään paikallaan.
- Jos `tags` jätetään antamatta tai se on `None`, funktio palauttaa uuden listan, jossa on vain
  `tag`. Jokainen tällainen kutsu saa oman listansa: aiempien kutsujen tagit eivät näy siinä.

`a is b` tarkistaa, viittaavatko molemmat nimet samaan olioon.

```python
add_tag("api")
# ['api']
add_tag("db")
# ['db']
tags = ["api"]
add_tag("db", tags) is tags
# True
```

## Miten tarkistat

```sh
uv run pycourse start fresh-default-list
uv run pycourse check fresh-default-list
uv run pycourse hint fresh-default-list
```

`start` luo tiedoston `work/fresh-default-list/solution.py`, jossa on tynkä.
