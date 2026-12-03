# Versioiden järjestys

Tämä jatkaa `@dataclass`-oppitunnin minieditoria: sama `Version`, mutta nyt kirjoitat luokan itse,
ja testit tarkistavat vertailut ja virheelliset versiomerkkijonot.

## Tehtävä

Kirjoita tiedostoon `solution.py`:

- `@dataclass(order=True) class Version`, jonka kentät ovat `major: int`, `minor: int` ja
  `patch: int` tässä järjestyksessä. Versioita verrataan lukujen mukaan: `1.10.0` on suurempi kuin
  `1.9.3`, ja `0.9.0` on pienempi kuin `0.10.0`;
- funktio `parse_version(text: str) -> Version`, joka jäsentää muotoa `MAJOR.MINOR.PATCH` olevan
  merkkijonon.

Jäsennyksen säännöt:

- Tyhjämerkeillä merkkijonon molemmissa päissä ei ole väliä: merkkijono siivotaan ensin
  `strip()`-kutsulla.
- Osia on täsmälleen kolme pisteillä erotettuina. Jokainen osa on yhdestä yhdeksään numeroa
  `0-9`. Etunollat ovat sallittuja: `1.02.0` antaa `Version(1, 2, 0)`.
- Mikä tahansa muu merkkijono on `ValueError`: `1.2`, `1.2.3.4`, `1..0`, `v1.2.3`, `1.-2.0`,
  `1. 2.0`, `1.1234567890.0` (kymmenen numeroa).
  `int()` hyväksyy itse arvot `"+2"`, `" 2"` ja `"1_0"`, joten pelkkä `int()`-tarkistus ei riitä.

```python
parse_version("1.10.0")
# Version(major=1, minor=10, patch=0)
sorted([parse_version("1.10.0"), parse_version("1.2.0")])
# [Version(major=1, minor=2, patch=0), Version(major=1, minor=10, patch=0)]
parse_version("1.2")
# ValueError
```

Älä vertaa versiomerkkijonoja: merkkijonoja verrataan merkki kerrallaan, ja `"1.10.0"` olisi
pienempi kuin `"1.2.0"`. Omaa `__lt__`-metodia ei `order=True`-asetuksen kanssa tarvita:
dataclass kirjoittaa itse kaikki neljä vertailua ja hylkää `TypeError`-poikkeuksella luokan, jossa
`__lt__` on jo valmiina.

## Miten tarkistat

```sh
uv run pycourse start version-ordering
uv run pycourse check version-ordering
uv run pycourse hint version-ordering
```

`start` luo tiedoston `work/version-ordering/solution.py`, jossa on tynkä. Sen rivi
`raise NotImplementedError` keskeyttää keskeneräisen funktion kutsun; se ei ole vertailumetodien
`NotImplemented`. Korvaa tämä rivi omalla toteutuksellasi.
