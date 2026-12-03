# Loppuvastus: lokimerkintöjen putki

Lokit ovat kasvaneet gigatavuihin, eikä niitä voi enää lukea kokonaan muistiin: päivystäjä
tarvitsee putken, joka ottaa avatun tiedoston rivit yksi kerrallaan ja antaa tarvittavat merkinnät
heti eteenpäin, ja lyhyille vienneille kärkilistan palveluista, jotka tuottavat eniten virheitä.

Tämä on projektin `devkit` kolmas vaihe: jatkat samaa tiedostoa `logtools.py` kansiossa
`work/devkit/`.

## Tehtävä

Tiedostoon `logtools.py` tulee kolme funktiota. Tuo allekirjoitusten tyypit näin:

```python
from collections.abc import Collection, Iterable, Iterator
```

`iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]` on merkintöjen
generaattori.

- `lines` on mikä tahansa iteroitava rivien lähde: lista, avattu tiedosto, toinen generaattori.
  Rivit voivat päättyä merkkiin `\n`.
- Jokainen rivi jäsennetään funktion `parse_line` sääntöjen mukaan; rivit, jotka eivät ole
  merkintöjä, ohitetaan hiljaa.
- Generaattori on laiska: itse kutsu ei lue mitään, ja kun seuraavaa merkintää pyydetään,
  generaattori lukee lähteestä `lines` täsmälleen niin monta riviä kuin siihen asti tarvitaan (sitä edeltävät
  ohitetut rivit ja itse merkinnän).

```python
records = iter_records(
    ["# header", "2026-01-05 09:00:01 INFO api request served in 12 ms"]
)
next(records)
# ('2026-01-05 09:00:01', 'INFO', 'api', 'request served in 12 ms')
```

`filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`
valitsee merkinnät ja on myös generaattori.

- `levels` ja `service` annetaan vain nimellä: `filter_records(records, levels={"ERROR"})`.
  Sijaintiin perustuva kutsu `filter_records(records, {"ERROR"})` antaa virheen `TypeError`.
- Merkintä pääsee läpi, jos sen taso kuuluu kokoelmaan `levels` ja sen palvelu on `service`. `None`
  tarkoittaa "ilman tätä suodatinta", ja tyhjä kokoelma `levels` ei päästä läpi yhtään merkintää.
- Merkintöjen järjestys säilyy.

`iter_records` ja `filter_records` käyvät yhdessä avatun tiedoston läpi rivi riviltä eivätkä pidä
sitä muistissa:

```python
with open("app.log", encoding="utf-8") as log:
    for record in filter_records(iter_records(log), levels={"ERROR"}):
        print(record)
```

`top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]` on erillinen
operaatio tekstille, joka on jo luettu kokonaan muistiin. Se palauttaa parit `(service, count)`
palveluille, joilla on vähintään yksi tason `level` merkintä.

- Lajittelu: merkintöjen määrän mukaan suurimmasta pienimpään, yhtä suurella määrällä palvelun
  nimen mukaan A:sta Z:aan.
- Listassa on enintään `limit` paria; `limit`, joka on pienempi kuin 1, antaa virheen
  `ValueError`.
- Jos tason merkintöjä ei ole yhtään, tulos on tyhjä lista `[]`.

```python
top_services(
    "2026-01-05 09:00:01 ERROR worker job 88 failed\n"
    "2026-01-05 09:00:02 ERROR api upstream returned 502\n"
    "2026-01-05 09:00:03 ERROR api upstream returned 503\n"
    "2026-01-05 09:00:04 ERROR billing payment declined\n",
    "ERROR",
)
# [('api', 2), ('billing', 1), ('worker', 1)]
```

`parse_line`, `count_levels` ja `summarize_by_service` toimivat kuten ennenkin. On kätevää, kun
kaikki tekstiä lukevat funktiot kulkevat funktion `iter_records` kautta.

## Miten tarkistat

```sh
uv run pycourse start boss-log-pipeline
uv run pycourse check boss-log-pipeline
uv run pycourse hint boss-log-pipeline
```

Testit lataavat tiedoston `work/devkit/logtools.py`, ja niiden esimerkkiloki on harjoituksen
tiedostossa `tests/data/service.log`. Myös aiempien vaiheiden tarkistusten
`uv run pycourse check boss-log-levels` ja `uv run pycourse check boss-log-summary` pitää mennä
läpi.

## Siirtyminen edellisestä vaiheesta

- Säilyy: tiedosto `logtools.py` ja funktiot `count_levels(text: str) -> dict[str, int]`,
  `parse_line(line: str) -> tuple[str, str, str, str] | None` ja
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]`; ne toimivat kuten ennenkin.
- Uutta: tiedostossa `logtools.py` tuonti `from collections.abc import Collection, Iterable, Iterator`
  ja funktiot `iter_records(lines: Iterable[str]) -> Iterator[tuple[str, str, str, str]]`,
  `filter_records(records: Iterable[tuple[str, str, str, str]], *, levels: Collection[str] | None = None, service: str | None = None) -> Iterator[tuple[str, str, str, str]]`
  ja `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`.
  `iter_records` ja `filter_records` ovat generaattoreita: ne antavat merkinnät funktion
  `parse_line` muodossa `(timestamp, level, service, message)` alkuperäisessä järjestyksessä.
  `top_services` palauttaa enintään `limit` paria `(service, count)` tasolle `level`: laskevan
  arvon `count` mukaan, tasatilanteessa palvelun nimen mukaan nousevasti; kun `limit < 1`, seuraa
  `ValueError`.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-log-pipeline --scaffold`
  antaa rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. Jos `work/devkit/logtools.py` on jo
  olemassa, `start` ei korvaa sitä: lisää uudet funktiot omaan tiedostoosi.
