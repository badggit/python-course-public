# Loppuvastus: devkitin komentorivi

Päivystyksen skriptit kutsuvat nyt `devkit`-komentoa itse ja päättävät paluukoodin perusteella,
mitä tehdä seuraavaksi, joten hiljainen virhe tai virhe stdout-virrassa rikkoo niiden koko ketjun.

Tämä on projektin `devkit` viides vaihe: komento saa `argparse`-pohjaiset alikomennot, selkeät
virheilmoitukset stderr-virtaan ja rehelliset paluukoodit.

## Tehtävä

Kansion `work/devkit/` rakenne tämän vaiheen jälkeen:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    cli.py
    logs.py
```

`logtools.py`, `devkit/__init__.py` ja `devkit/logs.py` pysyvät samoina kuin edellisessä
vaiheessa. Uusi tiedosto `devkit/cli.py` sisältää:

- `class DevkitError(Exception)` - virhe, josta komentorivi ilmoittaa käyttäjälle;
- `read_log(path: str | Path) -> str` - lukee tiedoston UTF-8-koodauksella ja palauttaa sen
  tekstin. `OSError` (tiedostoa ei ole, se on kansio, oikeudet puuttuvat) ja `UnicodeDecodeError`
  (tavut eivät ole UTF-8:aa) muuttuvat `DevkitError`-virheeksi tekstillä
  `cannot read PATH: REASON`, jossa `PATH` on polku siinä muodossa, jossa se annettiin, ja
  `REASON` on alkuperäisen poikkeuksen teksti (`str(error)`). Uusi virhe nostetaan muodossa
  `raise ... from error`, joten alkuperäinen on sen kentässä `__cause__`;
- `main(argv: list[str] | None = None) -> int` - jäsentää argumentit `argparse`-moduulilla
  asetuksin `prog="devkit"` ja `color=False` ja palauttaa paluukoodin. Python 3.14:stä alkaen
  `argparse` värittää usage-rivin ja virheet ANSI-koodeilla, jos ympäristö pyytää värejä,
  esimerkiksi `PYTHON_COLORS=1`; testi asettaa `PYTHON_COLORS=1` ja odottaa viestiä ilman värejä,
  ja `color=False` kytkee värit pois silloinkin. Alikomennot perivät `color`-lipun. `argv=None`
  tarkoittaa prosessin argumentteja (`sys.argv[1:]`). Suoraan kutsuttuna `main` palauttaa 0
  onnistuessaan ja 1, kun tulee `DevkitError`, ja `argparse`-moduulin argumenttivirhe nostaa
  `SystemExit(2)` eikä palauta arvoa 2.

`devkit/__main__.py` vain tuo nyt `main`-funktion moduulista `devkit.cli` ja antaa sen tuloksen
prosessille: `if __name__ == "__main__": raise SystemExit(main())`. Vaiheen 4 funktio `main`
poistuu tästä tiedostosta. Omassa `__main__.py`-tiedostossasi kelpaavat molemmat tuontimuodot:
`from devkit.cli import main` ja `from devkit.cli import main as main`. Rungossa on jälkimmäinen,
nimenomainen muoto: se kertoo linterille, että nimeä tarvitaan, vaikka käynnistyslohkoa ei vielä
ole.

Alikomennot (jokainen lukee `FILE`-tiedoston funktiolla `read_log`):

- `levels FILE` - yksi rivi `LEVEL COUNT` jokaista tasoa kohden järjestyksessä `DEBUG`, `INFO`,
  `WARN`, `ERROR`, nolla mukaan lukien (vaiheen 4 tuloste ei muutu);
- `services FILE` - yksi rivi palvelua kohden palvelujen aakkosjärjestyksessä:
  `SERVICE DEBUG=n INFO=n WARN=n ERROR=n`, jossa `n` on tason merkintöjen määrä, nolla mukaan
  lukien. Tulosteessa ovat vain palvelut, joilla on vähintään yksi merkintä; lokille, jossa ei ole
  merkintöjä, tuloste on tyhjä;
- `top FILE --level LEVEL [--limit N]` - rivit `SERVICE COUNT` funktiolta
  `top_services(text, LEVEL, N)`: merkintöjen määrän mukaan laskevasti, tasatilanteessa palvelun
  nimen mukaan A:sta Z:aan, enintään `N` riviä. `--level` on pakollinen ja hyväksyy vain arvot
  `DEBUG`, `INFO`, `WARN`, `ERROR` (`choices`). `--limit` on kokonaisluku (`type=int`), oletuksena
  3, ja vähintään 1. Valitsimet voi kirjoittaa ennen `FILE`-argumenttia ja sen jälkeen. Jos tason
  merkintöjä ei ole, tuloste on tyhjä.

Jokainen tulosterivi päättyy rivinvaihtoon `\n`, ja kentät erotetaan yhdellä välilyönnillä.

Esimerkki lokille, jossa on kaksi `INFO`-merkintää, yksi `WARN` ja viisi `ERROR`:

```sh
cd work/devkit
uv run --project ../.. python -m devkit services app.log
uv run --project ../.. python -m devkit top app.log --level ERROR --limit 2
```

```text
api DEBUG=0 INFO=1 WARN=0 ERROR=3
billing DEBUG=0 INFO=1 WARN=0 ERROR=1
worker DEBUG=0 INFO=0 WARN=1 ERROR=1
api 3
billing 1
```

`--project ../..` pitää komennot paketin ympäristössä myös projektin viimeisen vaiheen jälkeen,
kun `work/devkit/` saa oman `pyproject.toml`-tiedoston.

Paluukoodit ja virrat:

- Onnistuminen: tuloste stdout-virtaan, stderr-virtaan ei mitään, `main` palauttaa 0.
- `DevkitError`: yksi rivi `devkit: MESSAGE` stderr-virtaan (esimerkiksi
  `devkit: cannot read app.log: [Errno 2] No such file or directory: 'app.log'`), stdout-virtaan
  ei mitään, ei jäljitystä (traceback), `main` palauttaa 1. Yksi rivi luvataan poluille, joissa ei ole
  rivinvaihtoja: polku, jossa on CR- tai LF-merkki, päätyy viestiin sellaisenaan, ja tällaiset
  polut ovat tehtävän ulkopuolella.
- Käyttövirhe (alikomento tai `FILE` puuttuu, jokin muu alikomento, ylimääräinen argumentti, taso
  ei ole listalla, `--level` puuttuu, `--limit` ei ole kokonaisluku tai on pienempi kuin 1):
  stderr-virtaan `argparse`-moduulin viesti, joka alkaa tekstillä `usage: devkit`, stdout-virtaan
  ei mitään, paluukoodi 2. Argumentit tarkistetaan ennen tiedoston lukemista: väärällä tasolla koodi on 2,
  vaikka tiedostoa ei olisi.

Liput `--help` ja `-h` eivät kuulu sopimukseen: `argparse` tulostaa ohjeen stdout-virtaan ja
lopettaa prosessin koodilla 0, eikä tarkistus kutsu niitä.

## Miten tarkistat

```sh
uv run pycourse start boss-devkit-cli
uv run pycourse check boss-devkit-cli
uv run pycourse hint boss-devkit-cli
```

Testit ajavat `python -m devkit` -komennon erillisenä prosessina kansiosta `work/devkit/` ja
kutsuvat funktioita `read_log` ja `main` suoraan tiedostosta `work/devkit/devkit/cli.py`;
esimerkkiloki on harjoituksen tiedostossa `tests/data/service.log`. Myös aiempien vaiheiden
tarkistusten `uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline` ja `uv run pycourse check boss-devkit-package` pitää
mennä läpi.

## Siirtyminen edellisestä vaiheesta

- Pysyy: `logtools.py` ja siinä kuusi uudelleenvientiriviä moduulista `devkit.logs`,
  `devkit/__init__.py` (dokumenttimerkkijono), `devkit/logs.py` ja siinä `LEVELS` sekä funktiot
  `count_levels(text: str) -> dict[str, int]`,
  `parse_line(line: str) -> tuple[str, str, str, str] | None`,
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]`,
  `iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]`,
  `filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`
  ja `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`; komento
  `python -m devkit levels FILE` samalla tulosteella `LEVEL COUNT` ja koodi 2 viestillä
  `usage: devkit ...` stderr-virtaan käyttövirheessä.
- Uutta: tiedosto `devkit/cli.py`, jossa on `class DevkitError(Exception)`,
  `read_log(path: str | Path) -> str` ja `main(argv: list[str] | None = None) -> int`; alikomennot
  `services FILE` (rivit `SERVICE DEBUG=n INFO=n WARN=n ERROR=n`) ja
  `top FILE --level LEVEL [--limit N]` (rivit `SERVICE COUNT`); lukuvirhe on rivi
  `devkit: cannot read PATH: REASON` stderr-virtaan ja koodi 1; `devkit/__main__.py`, jossa on
  `from devkit.cli import main as main` ja `if __name__ == "__main__": raise SystemExit(main())`.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-devkit-cli --scaffold`
  antaa rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` luo tiedoston
  `devkit/cli.py` tyngillä, mutta jättää ennalleen toimivan vaiheen 4 `devkit/__main__.py`-tiedostosi:
  korvaa sen funktio `main` tuonnilla moduulista `devkit.cli` ja käynnistyslohkolla.
