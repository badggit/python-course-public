# Loppuvastus: rinnakkainen lataus

Palvelujen kysely yksi kerrallaan kestää liian kauan, ja kaikkien pyytäminen kerralla kaataa API:n.
Lataa rinnakkain, mutta enintään annettu määrä pyyntöjä kerrallaan.

Tämä on projektin `devkit` yhdeksäs vaihe: moduuli `devkit/aio.py` ajaa monta vaiheen 8 `fetch_json`-kutsua
`asyncio`-moduulilla, pitää samanaikaisten pyyntöjen rajan ja pysäyttää jonon ensimmäisen
virheen jälkeen.

## Tehtävä

Kansion `work/devkit/` rakenne tämän vaiheen jälkeen:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    aio.py
    api.py
    cli.py
    logs.py
    report.py
    repos.py
```

Vaiheiden 1-8 tiedostot pysyvät ennallaan. Uusi tiedosto `devkit/aio.py` tekee `import asyncio` ja
`from devkit.api import ApiError, fetch_json` ja sisältää:

- `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` -
  lataa jokaisen `urls`-sekvenssin osoitteen kutsulla `fetch_json(url, timeout)` ja palauttaa vastausten listan
  samassa järjestyksessä kuin `urls` eikä valmistumisjärjestyksessä. Toistettu osoite ladataan uudelleen: jokainen
  `urls`-sekvenssin alkio on oma pyyntönsä ja oma tuloksen alkionsa. Säännöt:
  - jokainen pyyntö tehdään tarkalleen näin: `await asyncio.to_thread(fetch_json, url, timeout)`.
    `fetch_json` tukkii säikeen, joten se toimii poolin säikeessä, ja tapahtumasilmukka on vapaa.
    Molemmat nimet haetaan kutsuhetkellä: `asyncio.to_thread` on moduulin `asyncio` attribuutti, ja
    `fetch_json` on moduulin `devkit/aio.py` globaali nimi. Testit korvaavat molemmat, joten älä kirjoita
    `from asyncio import to_thread`, älä tallenna funktioita etukäteen oletusargumenttiin tai
    sulkeumaan äläkä siirry säikeeseen muuta reittiä (`loop.run_in_executor`).
    Korutiinien sisällä ei saa olla tukkivia kutsuja (`time.sleep`, olion `threading.Semaphore`
    synkroninen `acquire()`-kutsu, suora `fetch_json`-kutsu): tällainen kutsu pysäyttää koko tapahtumasilmukan:
    muut tehtävät seisovat, eivätkä `asyncio`-aikakatkaisut laukea ajallaan. Yksi tapa rajoittaa
    samanaikaisten pyyntöjen määrää on `asyncio.Semaphore(limit)`;
  - samanaikaisesti on käynnissä enintään `limit` pyyntöä;
  - pyynnöt käynnistyvät `urls`-sekvenssin järjestyksessä: kun paikka vapautuu, sen saa seuraava osoite,
    jota ei ole vielä käynnistetty, ja se tekee heti `await asyncio.to_thread(...)`. Käynnistys
    on tulo korutiinin `asyncio.to_thread` runkoon tapahtumasilmukassa, kun sitä odotetaan `await`-lausekkeella.
    Itse kutsu `asyncio.to_thread(...)` vain luo korutiiniolion eikä käynnistä mitään;
    JS:ssä async-funktion kutsu suorittaa sen rungon heti ensimmäiseen `await`-kohtaan asti. Missä järjestyksessä säikeet
    sitten pääsevät palvelimelle, ratkaisee säikeiden ajoittaja, eikä sitä tarkisteta;
  - ensimmäinen virhe on ensimmäinen `ApiError`, joka tuli tapahtumasilmukkaan kutsusta
    `asyncio.to_thread` (ensimmäinen silmukkaan palaamisen ajan mukaan, ei paikan mukaan sekvenssissä `urls` eikä
    säikeiden sisäisten tapahtumien järjestyksen mukaan). `fetch_all` nostaa sen sellaisenaan:
    saman poikkeusolion myös silloin, kun olio on luokan `ApiError` aliluokan ilmentymä, ei uutta, ei käärittyä
    eikä `ExceptionGroup`-ryhmän sisällä. Sen
    `__cause__` ja `__context__` pysyvät sellaisina kuin `fetch_json` ne asetti: vastaukselle 404
    `__context__` on `urllib.error.HTTPError` (`__cause__` on `None`, koska `fetch_json`
    käyttää muotoa `raise ... from None`), ja osoitteen skeeman perusteella tehdyssä hylkäyksessä (`file:` tai `ftp:`) molemmat ovat `None`.
    Yksi poikkeus: jos nostat tämän virheen suoraan `except*`-lohkon sisällä, Python kirjoittaa sen
    `__context__`-kenttään itse ryhmän, ja `HTTPError` katoaa sieltä. Testit hyväksyvät tämän, koska
    `from None` pitää tracebackin siistinä, mutta parempi on muistaa virhe ja nostaa se
    koko `try`-lohkon jälkeen.
    Ensimmäisen virheen jälkeen jonosta ei käynnisty enää yhtään pyyntöä. Jo säikeissä käynnissä olevia
    pyyntöjä ei keskeytetä (korutiinin, joka odottaa `asyncio.to_thread`-kutsua, peruutus ei
    pysäytä itse säiettä), vaan ne päättyvät itsestään tai kaatuvat omaan `timeout`-rajaansa;
  - `limit`, joka on pienempi kuin 1, nostaa `ValueError`-poikkeuksen ennen yhtään pyyntöä, myös tyhjälle listalle
    `urls`;
  - `timeout` ei ole koko pyynnön määräaika vaan raja jokaiselle tukkivalle pistoketoiminnolle
    (yhteys, jokainen luku), kuten vaiheessa 8. Palvelin, joka lähettää rungon osissa taukojen kanssa,
    jotka ovat lyhyempiä kuin `timeout`, voi venyttää pyynnön pidemmäksi kuin `timeout`;
- `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` - tavallinen
  funktio (ei `async def`) synkroniselle koodille: palauttaa
  `asyncio.run(fetch_all(urls, limit=limit, timeout=timeout))`, eli välittää argumentit
  moduulin funktiolle `fetch_all` ja palauttaa sen listan sellaisenaan (testit korvaavat funktion `fetch_all`, joten
  älä toista sen työtä tässä omalla silmukallasi `fetch_json`-kutsujen yli). Jokainen kutsu luo oman tapahtumasilmukkansa,
  joten sitä ei saa kutsua jo käynnissä olevan silmukan sisältä: `asyncio.run` nostaa silloin
  `RuntimeError`-poikkeuksen.

## Miten tarkistat

```sh
uv run pycourse start boss-async-fetch
uv run pycourse check boss-async-fetch
uv run pycourse hint boss-async-fetch
```

Testit tarkistavat käynnistysten järjestyksen ja samanaikaisten kutsujen määrän. Aikarajoja tarvitaan
vain jumiutumisen havaitsemiseen. Osa tarkistuksista kulkee oikean `fetch_json`-funktion kautta
paikalliselle palvelimelle `http.server` osoitteessa `127.0.0.1` vapaassa portissa; testien ajan `no_proxy`
ja `NO_PROXY` ovat `*`. Palvelin laskee juuri käynnissä olevat pyynnöt ja vastaa poluissa:

| Polku | Tila | Content-Type | Runko |
|------|--------|--------------|------|
| `/item/N` | 200 | `application/json` | `{"item": N}` |
| `/missing` | 404 | `application/json` | `{"error": "not found"}` |
| `/null` | 200 | `application/json` | `null` |
| `/false` | 200 | `application/json` | `false` |
| `/zero` | 200 | `application/json` | `0` |

Virhetarkistuksessa palvelin pitää jokaista pyyntöä `/item/N`, kunnes se antaa vastauksen 404 polulle `/missing`, ja
vastaa sen jälkeen myös pyyntöön `/item/N` koodilla 404. Muut tarkistukset korvaavat funktion `aio.fetch_json`
valefunktiolla, joka odottaa testin signaalia, ja käärivät funktion `asyncio.to_thread`: kääre
kirjaa jokaisen käynnistyksen osoitteen ja laskee kutsut, jotka eivät ole vielä päättyneet. Näin testi näkee
käynnistysten järjestyksen ja käynnissä olevien pyyntöjen määrän ilman kilpailua ajasta.

Myös aiempien vaiheiden tarkistusten `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit` ja
`uv run pycourse check boss-api-client` pitää mennä läpi.

## Siirtyminen edellisestä vaiheesta

- Pysyy: `logtools.py` ja siinä kuusi uudelleenvientiriviä moduulista `devkit.logs`, `devkit/__init__.py`
  (dokumenttimerkkijono), `devkit/logs.py`, `devkit/cli.py` ja `devkit/__main__.py` alikomentoineen
  `levels`, `services` ja `top`; `devkit/repos.py`, jossa on `@dataclass(frozen=True) class Repo` ja
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` ja
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/report.py`, jonka ensimmäinen
  rivi on `# pyright: strict`; `devkit/api.py`, jossa on `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` (tämän vaiheen testit kutsuvat sitä funktioiden
  `fetch_all` ja `fetch_all_sync` kautta ja odottavat vastaukselle 404 poikkeusta `ApiError`, jonka `__context__`-kentässä on `urllib.error.HTTPError` tai edellä mainittu `except*`-ryhmä,
  ja korvaavat sen myös funktiolla, joka nostaa valmiin `ApiError`-olion) ja `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`.
- Uutta: tiedosto `devkit/aio.py`, jossa on `import asyncio`,
  `from devkit.api import ApiError, fetch_json`,
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` ja
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-async-fetch --scaffold` antaa
  rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` lisää vain uuden
  tiedoston `devkit/aio.py` tyngillä, muut tiedostosi pysyvät ennallaan.
