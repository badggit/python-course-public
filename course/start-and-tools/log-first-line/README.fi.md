# Lokin ensimmäinen rivi

Tämä jatkaa ensimmäisen oppitunnin minieditoria: sama funktio, mutta nyt sen tarkistavat paketin
testit, ja niissä on reunatapauksia.

## Tehtävä

Kirjoita tiedostoon `solution.py` funktio `first_line(text: str) -> str`. Se saa lokin koko tekstin
ja palauttaa ensimmäisen ei-tyhjän rivin ilman tyhjämerkkejä reunoilla: välilyöntejä, sarkaimia ja
muita merkkejä, jotka `strip()` poistaa, esimerkiksi `\v` ja `\f`. Pelkistä tyhjämerkeistä
koostuva rivi lasketaan tyhjäksi. Jos ei-tyhjiä rivejä ei ole lainkaan, funktio palauttaa tyhjän
merkkijonon `""`.

Lokirivin muoto:

```text
DATE TIME LEVEL SERVICE MESSAGE
2026-01-05 09:00:01 INFO api request served in 12 ms
```

- Rivien lopussa on `\n` tai `\r\n`. Pilko teksti kutsulla `text.split("\n")`, ja rivin
  lopun `\r` poistaa `strip()`. `splitlines()` pilkkoo myös merkkien `\v`, `\f` ja `\u2028`
  kohdalta, mutta sopimuksen mukaan rivi päättyy vain merkkiin `\n`.
- Rivin sisäiset välilyönnit jäävät ennalleen, vain reunat poistetaan.
- Rivin kenttiä ei tässä jäsennetä: tarvitset koko rivin sellaisenaan.

```python
first_line("\n   \n  2026-01-05 09:00:01 INFO api ok  \nnext line\n")
# '2026-01-05 09:00:01 INFO api ok'
first_line("\n  \n")
# ''
first_line("\vINFO\f")
# 'INFO'
```

## Miten tarkistat

```sh
uv run pycourse start log-first-line
uv run pycourse check log-first-line
uv run pycourse hint log-first-line
```

`start` luo tiedoston `work/log-first-line/solution.py`, jossa on tynkä. Testien esimerkkiloki on
harjoituksen tiedostossa `tests/data/service.log`: siinä on tyhjiä rivejä alussa ja välilyöntejä
reunoilla.
