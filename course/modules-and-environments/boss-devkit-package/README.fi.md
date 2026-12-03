# Loppuvastus: paketti devkit

Naapurivuoron kollegat haluavat laskea tasot omista lokeistaan, mutta eivät halua kopioida tiedostoasi:
he tarvitsevat yhden komennon, joka käynnistyy projektikansiosta.

Tämä on projektin `devkit` neljäs vaihe: tiedoston `logtools.py` funktioista tulee paketti `devkit`, jonka
käynnistyskohta on `python -m devkit`.

## Tehtävä

Kansion `work/devkit/` rakenne tämän vaiheen jälkeen:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    logs.py
```

- `devkit/__init__.py` - vain moduulin dokumentaatiomerkkijono. Tämä tiedosto tekee kansiosta `devkit/` paketin.
- `devkit/logs.py` - vakio `LEVELS` ja kaikki vaiheiden 1-3 funktiot samoilla allekirjoituksilla ja samalla
  toiminnalla, siirrettyinä tiedostosta `logtools.py`.
- `logtools.py` - yhteensopivuusmoduuli, johon jäävät vain uudelleenviennit, yksi nimi
  riviä kohden, eksplisiittisessä muodossa:

```python
from devkit.logs import count_levels as count_levels
from devkit.logs import filter_records as filter_records
from devkit.logs import iter_records as iter_records
from devkit.logs import parse_line as parse_line
from devkit.logs import summarize_by_service as summarize_by_service
from devkit.logs import top_services as top_services
```

  Muoto `import NAME as NAME` kertoo lintereille ja pyrightille, että nimi on tuotu
  edelleen annettavaksi eikä unohtunut.
- `devkit/__main__.py` - funktio `main() -> None`, jota kutsuu tiedoston lopussa oleva lohko
  `if __name__ == "__main__": main()`.

Komento `python -m devkit levels FILE` lukee tiedoston UTF-8-muodossa ja tulostaa yhden rivin
`LEVEL COUNT` kullekin tasolle järjestyksessä `DEBUG`, `INFO`, `WARN`, `ERROR` ja päättyy sitten
koodilla 0. Esimerkiksi lokille, jossa on kaksi `INFO`-merkintää, yksi `WARN` ja viisi `ERROR`:

```sh
cd work/devkit
uv run --project ../.. python -m devkit levels app.log
```

```text
DEBUG 0
INFO 2
WARN 1
ERROR 5
```

`--project ../..` ajaa komennon paketin ympäristössä (sen juuri on kaksi kansiota kansion
`work/devkit/` yläpuolella). Niin kauan kuin kansiossa `work/devkit/` ei ole omaa
`pyproject.toml`-tiedostoa, pelkkä `uv run` löytää saman ympäristön, mutta projektin viimeisessä
vaiheessa tiedosto ilmestyy sinne, ja pelkkä `uv run` loisi kansioon `work/devkit/` uuden tyhjän
ympäristön.

Kaikilla muilla argumenteilla (argumentti FILE puuttuu, argumentteja ei ole lainkaan, toinen komento, ylimääräinen argumentti)
komento tulostaa virtaan stderr käyttöohjeviestin, joka alkaa merkkijonolla `usage: devkit`, ei tulosta
mitään virtaan stdout ja lopettaa prosessin koodilla 2. Yksi rivi
`usage: devkit levels FILE` riittää: se on `argparse`-muoto, johon komento siirtyy seuraavassa
vaiheessa.

Valitsimet `--help` ja `-h` eivät kuulu sopimukseen: tarkistus ei kutsu niitä, ja voit käsitellä ne
miten haluat. Seuraavassa vaiheessa `argparse` tulostaa ohjeen virtaan stdout ja lopettaa prosessin koodilla 0.

Tuo funktiot paketin sisällä koko polulla `from devkit.logs import count_levels`.
`python -m devkit` ajetaan kansiosta `work/devkit/`: tämä kansio tulee listan `sys.path` alkuun, ja paketti
`devkit` löytyy nimellä.

## Miten tarkistat

```sh
uv run pycourse start boss-devkit-package
uv run pycourse check boss-devkit-package
uv run pycourse hint boss-devkit-package
```

Testit ajavat komennon `python -m devkit` erillisenä prosessina kansiosta `work/devkit/` ja lataavat
tiedoston `work/devkit/logtools.py`; niiden esimerkkiloki on harjoituksen tiedostossa `tests/data/service.log`.
Myös edellisten vaiheiden tarkistusten `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary` ja `uv run pycourse check boss-log-pipeline` pitää
mennä läpi: ne lataavat yhä tiedoston `logtools.py`.

## Siirtyminen edellisestä vaiheesta

- Säilyy: tiedosto `logtools.py` samoilla allekirjoituksilla ja toiminnalla, nyt uudelleenvienteinä moduulista
  `devkit.logs`:
  - `count_levels(text: str) -> dict[str, int]`;
  - `parse_line(line: str) -> tuple[str, str, str, str] | None`;
  - `summarize_by_service(text: str) -> dict[str, dict[str, int]]`;
  - `iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]`;
  - `filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`;
  - `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`.
- Uutta: paketti `devkit/`, jossa on tiedostot `devkit/__init__.py` (dokumentaatiomerkkijono),
  `devkit/logs.py` (`LEVELS = ("DEBUG", "INFO", "WARN", "ERROR")`, tuonti
  `from collections.abc import Collection, Iterable, Iterator` ja yllä olevat funktiot) ja
  `devkit/__main__.py`, jossa on `main() -> None`, sekä komento `python -m devkit levels FILE`, joka
  tulostaa rivit `LEVEL COUNT` ja päättyy koodilla 0; käyttövirhe on viesti
  `usage: devkit ...` virrassa stderr ja koodi 2.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-devkit-package --scaffold` antaa
  rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` luo paketin uudet tiedostot
  tynkineen, mutta jättää toimivan `logtools.py`-tiedostosi: siirrä sen funktiot tiedostoon `devkit/logs.py` ja
  korvaa ne tiedostossa `logtools.py` uudelleenvientiriveillä.
