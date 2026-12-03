# Loppuvastus: tyypitetty devkit

`devkit` on tullut tiimin yhteiseksi työkaluksi, ja mikä tahansa muutos voi rikkoa jonkun toisen
skriptin: anna pyrightin löytää tällaiset virheet ennen päivystäjää.

Tämä on projektin `devkit` seitsemäs vaihe: palvelukohtainen raportti kuvataan tyypeillä
`Protocol` ja `TypedDict`, ja raporttitiedosto läpäisee pyrightin tiukan tarkistuksen.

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
    report.py
    repos.py
```

Vaiheiden 1-6 tiedostot pysyvät ennallaan. Uusi tiedosto `devkit/report.py` alkaa kommenttirivillä
`# pyright: strict` (tiedoston ensimmäinen rivi) ja sisältää:

- `class LogSource(Protocol)`, jossa on metodi `def read_text(self) -> str: ...` - kaikki, millä on
  tällainen metodi, esimerkiksi `pathlib.Path` tai oma luokka ilman periytymistä. `read_text()`
  kutsutaan ilman argumentteja, joten tyypille `Path` merkistökoodauksen valitsee tulkki:
  Python 3.15 toimii oletuksena UTF-8-tilassa, ja jos sen kytkee pois (`PYTHONUTF8=0`), `Path`
  luetaan lokaalin merkistökoodauksella;
- `class ServiceReport(TypedDict)`, jonka kentät ovat tässä järjestyksessä: `service: str`,
  `counts: dict[str, int]`, `total: int`;
- `build_report(source: LogSource) -> list[ServiceReport]` - lukee lokin tekstin kutsulla
  `source.read_text()` (yksi kutsu) ja palauttaa yhden raportin palvelua kohden palvelujen
  aakkosjärjestyksessä. Lokin merkinnät lasketaan edellisten vaiheiden sääntöjen mukaan, kuten
  funktiossa `summarize_by_service`. Kentässä `counts` on aina neljä avainta `DEBUG`, `INFO`,
  `WARN`, `ERROR` tässä järjestyksessä, nolla mukaan lukien, ja arvot ovat `int`; `total` on
  kentän `counts` summa (`int`). Raporttiin tulevat vain palvelut, joilla on vähintään yksi
  merkintä; lokille, jossa ei ole merkintöjä, tulos on tyhjä lista;
- `worst_service(reports: Sequence[ServiceReport]) -> str | None` - sen palvelun nimi, jolla on
  eniten `ERROR`-merkintöjä (`counts["ERROR"]`). Tasatilanteessa voittaa aakkosjärjestyksessä
  aiempi nimi, olivat raportit missä järjestyksessä tahansa. Jos missään raportissa ei ole
  `ERROR`-merkintöjä (tai lista on tyhjä), tulos on `None`. Syötteen raporteilla on kaikki neljä
  avainta kentässä `counts`, kuten funktion `build_report` raporteilla.

Esimerkiksi lokille, jossa palvelulla `api` on `ERROR`-merkintöjä (2), palvelulla `billing` (2)
ja palvelulla `cron` kolme `WARN`-merkintää, `worst_service(build_report(source))` palauttaa
`"api"`.

Oma tyyppitarkistuskomento kansiosta `work/devkit/`:

```sh
cd work/devkit
uv run --project ../.. pyright devkit/report.py
```

Sen pitää päättyä koodiin 0 (`0 errors`). pyright ajetaan kansiosta `work/devkit/`, joten
`from devkit.logs import ...` tiedostossa `report.py` löytyy. `--project ../..` ottaa käyttöön
paketin ympäristön (sen juuri on kaksi kansiota ylempänä): viimeisessä vaiheessa
`work/devkit/` saa oman `pyproject.toml`-tiedoston, ja pelkkä `uv run` loisi sinne uuden tyhjän
ympäristön ilman pyrightia. pyright kuuluu paketin riippuvuuksiin; se tarvitsee Node.js:n
PATH-polulle (katso paketin README-tiedoston kohta Asennus): ilman komentoa `node` testi kaatuu
heti viestiin `Node.js is required for this boss` eikä lataa Node.js:ää itse. Testi ajaa pyrightin
asetuksella `PYRIGHT_PYTHON_IGNORE_WARNINGS=1`, jotta se ei menisi PyPI:hin tarkistamaan uutta
versiota, ja poistaa sen ympäristöstä muut `PYRIGHT_PYTHON_*`-muuttujat: testi ottaa pyrightin
aina paketista ja `node`-komennon PATH-polulta. Testi itse ajaa komennon `python -P -m pyright`:
lippu `-P` ei lisää käynnistyskansiota listaan `sys.path`, joten oma tiedostosi `pyright.py`
kansiossa `work/devkit/` ei korvaa pyrightia. Yllä oleva komento `pyright` ei myöskään katso tähän
kansioon.

Sitten testi kopioi kaikki työkansion `.py`- ja `.pyi`-tiedostot rakenne säilyttäen (`devkit/`,
`logtools.py` ja omat apumoduulisi; `tests/`, `__pycache__` ja piilokansiot kuten `.venv` eivät
kopioidu) väliaikaiseen kansioon yhdessä harjoituksen tiedoston
`tests/data/typed_caller.py` kanssa satunnaisella nimellä muotoa `_pycourse_typed_caller_....py`,
jotta se ei korvaisi samannimistä tiedostoasi (siinäkin on `# pyright: strict`), ja ajaa pyrightin siellä
molemmille tiedostoille. Tämä tiedosto tuo nimet `LogSource`, `ServiceReport`, `build_report` ja
`worst_service`, antaa sellaisen lähdeluokan olion, joka ei periydy luokasta `LogSource`, ja sijoittaa tulokset
määriteltyjen tyyppien muuttujiin, esimerkiksi `name: str | None = worst_service(reports)`. Siksi
liian laaja annotaatio kuten `-> object` läpäisee itse tiedoston `report.py` tarkistuksen, mutta ei testiä.
Lisäksi se tuo luokan `Repo` vaiheen 6 tiedostosta `devkit/repos.py` ja vertaa `typing.assert_type`-kutsulla
viiden kentän tyyppejä: `name: str`, `language: str`, `stars: int`, `archived: bool` ja
`topics: tuple[str, ...]`. Vaiheen 6 testit tarkistavat vain arvot ajon aikana, ja kenttien
annotaatiot tarkistaa tämä vaihe; pyright näkee tiedoston `devkit/repos.py`, koska se on kopiossa.

## Miten tarkistat

```sh
uv run pycourse start boss-typed-devkit
uv run pycourse check boss-typed-devkit
uv run pycourse hint boss-typed-devkit
```

Testit lataavat tiedoston `work/devkit/devkit/report.py`, antavat sen funktioille argumenteiksi
`pathlib.Path`-olion ja oman lähdeluokkansa olion ja ajavat pyrightin erillisenä prosessina kansiosta
`work/devkit/`; esimerkkiloki on harjoituksen tiedostossa `tests/data/service.log`. Myös
edellisten vaiheiden tarkistusten
`uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline`, `uv run pycourse check boss-devkit-package`,
`uv run pycourse check boss-devkit-cli` ja `uv run pycourse check boss-repo-models` pitää
mennä läpi.

## Siirtyminen edellisestä vaiheesta

- Pysyy: `logtools.py` ja siinä kuusi uudelleenvientiriviä moduulista `devkit.logs`,
  `devkit/__init__.py` (dokumenttimerkkijono), `devkit/logs.py` ja siinä `LEVELS` sekä vaiheiden
  1-3 funktiot, muun muassa `summarize_by_service(text: str) -> dict[str, dict[str, int]]`;
  `devkit/cli.py` ja `devkit/__main__.py` alikomennoilla `levels`, `services` ja `top`;
  `devkit/repos.py`, jossa on `Repo`, `load_repos` ja `summarize_repos`. Vaihe tarkistaa luokan
  `Repo` viiden kentän tarkat annotaatiot: `name: str`, `language: str`, `stars: int`,
  `archived: bool` ja `topics: tuple[str, ...]`.
- Uutta: tiedosto `devkit/report.py`, jonka ensimmäinen rivi on `# pyright: strict`,
  `class LogSource(Protocol)` (`def read_text(self) -> str: ...`),
  `class ServiceReport(TypedDict)` (`service: str`, `counts: dict[str, int]`, `total: int`),
  `build_report(source: LogSource) -> list[ServiceReport]` ja
  `worst_service(reports: Sequence[ServiceReport]) -> str | None`; komento
  `uv run --project ../.. pyright devkit/report.py` kansiosta `work/devkit/` päättyy koodiin 0.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-typed-devkit --scaffold`
  antaa rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` lisää vain uuden
  tiedoston `devkit/report.py` tyngillä, ja muut tiedostosi jäävät ennalleen.
