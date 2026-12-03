# Loppuvastus: lokitasojen laskuri

Päivystäjä lähetti palvelun lokin ja kysyy, montako virhettä siinä on, ja sinä perustat oman
`devkit`-projektisi ja kirjoitat ensimmäiseksi tasojen laskurin.

Tämä on projektin `devkit` ensimmäinen vaihe. Se kasvaa kurssin loppuun asti yhdessä kansiossa
`work/devkit/`: jokainen seuraava loppuvastus lisää siihen uusia funktioita ja tiedostoja.

## Tehtävä

Kirjoita tiedostoon `logtools.py` funktio `count_levels(text: str) -> dict[str, int]`. Se saa
lokin koko tekstin ja palauttaa kunkin tason merkintöjen määrän.

Lokirivin muoto:

```text
DATE TIME LEVEL SERVICE MESSAGE
2026-01-05 09:00:01 INFO api request served in 12 ms
```

- Lokirivien lopussa on `\n` tai `\r\n` (merkin `\n` edessä olevan `\r`-merkin poistaa
  `strip()`), yksittäinen `\r` ei kuulu sopimukseen. Pilko annettu merkkijono `text` kutsulla
  `text.split("\n")`: `splitlines()` pilkkoo myös merkkien `\v`, `\f` ja `\u2028` kohdalta, eikä
  riveittäin luettu tiedosto toimi niin.
- Kentät erotetaan tyhjämerkeillä (välilyönnit, sarkaimet), ja kenttien välissä niitä voi olla
  useita. `MESSAGE` on koko rivin loppuosa, ja siinä voi olla välilyöntejä.
- Tasot: `DEBUG`, `INFO`, `WARN`, `ERROR`, vain isoilla kirjaimilla.
- Tarkistukset tehdään tässä järjestyksessä. Ensin: jos `line.strip().startswith("#")` on tosi, rivi on
  kommentti, ja se ohitetaan, vaikka kentät sopisivat: `# ignored ERROR api message` antaa 5 osaa,
  joista kolmas on `ERROR`, mutta se ei ole merkintä. Sitten rivi on merkintä, jos
  `line.strip().split(maxsplit=4)` antaa tasan 5 osaa ja kolmas osa on yksi neljästä tasosta.
  Rivin alussa ja lopussa olevat tyhjämerkit eivät vaikuta tarkistukseen.
- Kaikki muu ohitetaan hiljaa: tyhjät rivit ja pelkistä välilyönneistä koostuvat rivit, tuntematon
  taso (`WARNING`) tai toisella kirjainkoolla kirjoitettu taso (`info`) ja rivit, joissa on alle 5
  kenttää. Päivämäärää ja kellonaikaa ei tarkisteta.

Tulos on sanakirja, jossa on aina kaikki neljä avainta järjestyksessä `DEBUG`, `INFO`, `WARN`,
`ERROR`; taso, jolla ei ole merkintöjä, antaa `0`. `dict`-sanakirjan avainten järjestys on
lisäysjärjestys, kuten JS:n `Map`-rakenteella. Puuttuvan avaimen lukeminen toimii kuitenkin eri
tavalla: Nodessa tyhjän `Map`-rakenteen `counts.get("WARN")` palauttaa `undefined`, mutta
Pythonissa `counts["WARN"]` ilman tällaista avainta nostaa `KeyError`-poikkeuksen.

```python
count_levels("2026-01-05 09:00:01 INFO api request served in 12 ms\n")
# {'DEBUG': 0, 'INFO': 1, 'WARN': 0, 'ERROR': 0}
```

## Miten tarkistat

```sh
uv run pycourse start boss-log-levels
uv run pycourse check boss-log-levels
uv run pycourse hint boss-log-levels
```

`start` luo tiedoston `work/devkit/logtools.py`, jossa on tynkä. Testit lataavat juuri tämän
tiedoston, ja niiden esimerkkiloki on harjoituksen tiedostossa `tests/data/service.log`.

## Siirtyminen edellisestä vaiheesta

- Uutta: tiedosto `logtools.py` ja siinä funktio `count_levels(text: str) -> dict[str, int]`.
  Sanakirjassa on aina avaimet `DEBUG`, `INFO`, `WARN`, `ERROR` juuri tässä järjestyksessä, arvot
  ovat kokonaislukuja `int`, ja tasolla, jolla ei ole merkintöjä, arvo on `0`.
- Tämä on ensimmäinen vaihe, joten siirrettävää ei vielä ole. Seuraavissa vaiheissa siirrä
  projektisi itse kansioon `work/devkit/`; `pycourse start boss-log-levels --scaffold` antaa
  rungon, jossa on vain tynkiä, eikä koske tiedostoihisi.
