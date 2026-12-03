# Loppuvastus: lokin yhteenveto palveluittain

Nyt lokeja lähettää useampi palvelu yhtä aikaa, ja päivystäjä haluaa nähdä kunkin palvelun virheet
erikseen eikä yhtenä yhteisenä kasana.

Tämä on projektin `devkit` toinen vaihe: jatkat samaa tiedostoa `logtools.py` kansiossa `work/devkit/`.

## Tehtävä

Tiedostoon `logtools.py` tulee kaksi funktiota.

`parse_line(line: str) -> tuple[str, str, str, str] | None` jäsentää yhden lokirivin merkinnäksi
`(timestamp, level, service, message)` tai palauttaa `None`, jos rivi ei ole merkintä.

- `timestamp` on päivämäärä ja kellonaika yhdellä välilyönnillä yhteen liitettyinä: `"2026-01-05 09:00:01"`.
- `message` on koko rivin loppuosa, jonka sisällä välilyönnit ovat sellaisinaan, kaksinkertaisetkin.
- Merkinnän säännöt ovat samat kuin edellisessä vaiheessa ja samassa järjestyksessä. Ensin rivi,
  jolle `line.strip().startswith("#")` on tosi, on kommentti ja antaa `None`, vaikka kentät
  sopisivat. Sitten rivi on merkintä, jos `line.strip().split(maxsplit=4)` antaa täsmälleen 5 osaa
  ja kolmas osa on jokin tasoista `DEBUG`, `INFO`, `WARN`, `ERROR`. Tyhjät rivit, tuntematon taso
  tai taso eri kirjainkoossa ja alle 5 kentän rivit antavat myös `None`.

```python
parse_line("2026-01-05 09:00:01 INFO api request served in 12 ms")
# ('2026-01-05 09:00:01', 'INFO', 'api', 'request served in 12 ms')
parse_line("# ignored ERROR api message")
# None
```

Toinen rivi antaa `None`, vaikka `split` antaa 5 osaa, joista kolmas on `ERROR`: rivi alkaa
merkillä `#`, ja kommentti tarkistetaan ennen merkintää.

`summarize_by_service(text: str) -> dict[str, dict[str, int]]` laskee kunkin tason merkinnät
erikseen jokaiselle palvelulle.

- Ulomman sanakirjan avaimet ovat palvelut aakkosjärjestyksessä. Palvelu tulee yhteenvetoon vain,
  jos sillä on ainakin yksi merkintä.
- Jokaisella palvelulla on oma sanakirja, jossa on kaikki neljä tasoa järjestyksessä `DEBUG`,
  `INFO`, `WARN`, `ERROR`; taso ilman merkintöjä antaa `0`.
- Tyhjä teksti antaa tyhjän sanakirjan `{}`.

```python
summarize_by_service(
    "2026-01-05 09:00:01 INFO worker job 88 started\n"
    "2026-01-05 09:00:02 ERROR billing payment declined\n"
)
# {'billing': {'DEBUG': 0, 'INFO': 0, 'WARN': 0, 'ERROR': 1},
#  'worker': {'DEBUG': 0, 'INFO': 1, 'WARN': 0, 'ERROR': 0}}
```

Edellisen vaiheen `count_levels` jää ja laskee samat merkinnät. On kätevää, kun molemmat funktiot
jäsentävät rivit funktion `parse_line` kautta.

## Miten tarkistat

```sh
uv run pycourse start boss-log-summary
uv run pycourse check boss-log-summary
uv run pycourse hint boss-log-summary
```

Testit lataavat tiedoston `work/devkit/logtools.py`, ja niiden esimerkkiloki on harjoituksen
tiedostossa `tests/data/service.log`. Myös edellisen vaiheen tarkistuksen
`uv run pycourse check boss-log-levels` pitää mennä läpi.

## Siirtyminen edellisestä vaiheesta

- Jää: tiedosto `logtools.py` ja funktio `count_levels(text: str) -> dict[str, int]` samalla
  toiminnalla.
- Tulee: tiedostoon `logtools.py` funktiot `parse_line(line: str) -> tuple[str, str, str, str] | None`
  ja `summarize_by_service(text: str) -> dict[str, dict[str, int]]`. `parse_line` palauttaa
  monikon `(timestamp, level, service, message)` ja tyhjälle, kommentoidulle tai virheelliselle
  riville `None`. `summarize_by_service` palauttaa palvelut aakkosjärjestyksessä; jokaisella
  palvelulla on kaikki neljä tasoa `DEBUG`, `INFO`, `WARN`, `ERROR` tässä järjestyksessä, ja tason
  ilman merkintöjä arvo on `0`.
- Siirrä projektisi kansioon `work/devkit/` itse; `pycourse start boss-log-summary --scaffold` antaa
  rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. Jos `work/devkit/logtools.py` on jo
  olemassa, `start` ei korvaa sitä: lisää uudet funktiot omaan tiedostoosi.
