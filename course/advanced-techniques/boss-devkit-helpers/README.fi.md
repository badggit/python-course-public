# Loppuvastus: uusinta ja ajanmittaus

Verkko katkeilee välillä: pyyntö epäonnistuu, ja sekunnin päästä se menee läpi. Päivystäjä haluaa,
että `devkit` toistaa tällaiset kutsut itse ja näyttää, kuinka kauan kukin toiminto kesti.

Tämä on projektin `devkit` kymmenes vaihe: moduuli `devkit/helpers.py`, jossa on uusintadekoraattori
ja kontekstinhallitsija ajan mittaamiseen. Käärityn funktion nimen ja dokumenttimerkkijonon pitää
pysyä ennallaan.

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
    helpers.py
    logs.py
    report.py
    repos.py
```

Vaiheiden 1-9 tiedostot pysyvät ennallaan. Uudessa tiedostossa `devkit/helpers.py` on:

- `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]` -
  dekoraattoritehdas: `@retry(3)` rivin `def` yläpuolella antaa funktion, jolla on samat argumentit
  ja sama tulos. Säännöt:
  - alkuperäistä funktiota kutsutaan yhteensä enintään `times` kertaa, joka kerta samoilla
    argumenteilla; ensimmäinen onnistunut kutsu palauttaa tuloksensa heti, kutsujen välillä ei ole taukoja;
  - uusinta tehdään vain monikon `exceptions` poikkeuksille, kuten lauseessa `except exceptions:`:
    myös monikon tyypin aliluokka lasketaan. Mikä tahansa muu poikkeus menee ulos heti sen kutsun
    jälkeen, jossa se syntyi. Oletusarvo `(Exception,)` ei nappaa poikkeuksia,
    jotka eivät periydy luokasta `Exception`, esimerkiksi `KeyboardInterrupt` ja `SystemExit`;
  - jos kaikki `times` kutsua epäonnistuivat, ulos menee viimeisen kutsun poikkeus, sama olio,
    ei uusi eikä kääritty;
  - kun `times` on pienempi kuin 1, `ValueError` nostetaan heti kutsussa `retry(times)`, ennen kuin dekoraattori
    saa funktion;
  - kääre on tehty funktiolla `functools.wraps`: tuloksella on samat `__name__` ja `__doc__` kuin
    alkuperäisellä funktiolla, ja `__wrapped__` on itse alkuperäinen funktio;
- `@contextmanager def timed(label: str) -> Generator[None]` - kontekstinhallitsija lausetta
  `with timed("load repos"):` varten. Sanan `as` jälkeiseen nimeen tuleva arvo on `None`. Kun lohko päättyy, `timed`
  kirjoittaa virtaan `sys.stderr` yhden rivin `LABEL took S.SSS s`, jonka lopussa on rivinvaihto (yksi
  rivi luvataan `label`-arvolle, jossa ei ole merkkejä CR ja LF: tällainen merkki päätyy tulosteeseen sellaisenaan,
  esimerkiksi `timed("one\ntwo")` antaa kaksi riviä; tällaiset nimiöt eivät kuulu tehtävään): `LABEL` on
  `label`, `S.SSS` on lohkon aika sekunteina kolmella desimaalilla pisteen jälkeen
  (`f"{seconds:.3f}"`), esimerkiksi `load repos took 0.012 s`. Aika on kahden kutsun
  `time.perf_counter()` erotus (kun on tehty `import time`, nimenomaan moduulin `time` kautta): toinen lohkoon tultaessa,
  toinen siitä poistuttaessa. Ennen lohkon loppua se ei kirjoita mitään.
  Rivi kirjoitetaan myös silloin, kun lohko nostaa poikkeuksen, ja itse poikkeus menee ulos
  sellaisenaan: `timed` ei niele sitä eikä korvaa sitä. Virtaan `sys.stdout` `timed` ei kirjoita mitään: vaiheesta 12
  alkaen stdout on MCP-protokollan käytössä. Tuloksen tyyppi on `Generator[None]`, ei `Iterator[None]`:
  pyright tiukassa tilassa pitää tyyppiä `Iterator` funktiolla, jolla on `@contextmanager`, vanhentuneena.

## Miten tarkistat

```sh
uv run pycourse start boss-devkit-helpers
uv run pycourse check boss-devkit-helpers
uv run pycourse hint boss-devkit-helpers
```

Testit eivät kutsu funktiota `sleep`, ja tarkan keston ne tarkistavat vain valekelloilla. Yksi
tarkistus korvaa funktion `time.perf_counter` kellolla, joka näyttää `1.0`, kunnes testi vaihtaa sen lohkon `with` sisällä, ja `3.5`
sen jälkeen. Lohkon sisällä kelloa on luettu tasan kerran, poistumisen jälkeen lukukertoja on yhteensä tasan kaksi, ja
testi odottaa riviä `load repos took 2.500 s`; siksi muut kellot (`time.time()`, `time.monotonic()`) ja
`from time import perf_counter` (nimi, joka on otettu ennen korvausta) eivät läpäise tätä tarkistusta. Muissa
tarkistuksissa `timed`-rivistä tarkistetaan vain muoto: kaksi muototarkistusta kutsuu `timed`-hallitsijaa
oikealla funktiolla `time.perf_counter()`, joten sekuntien määrä voi niissä olla mikä tahansa. Testit dekoroivat
valefunktion, joka epäonnistuu annetuilla poikkeuksilla ja laskee kutsunsa, ja lukevat
stdoutin ja stderrin pytestin `capsys`-kiinnikkeellä.

Myös aiempien vaiheiden tarkistusten `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client` ja `uv run pycourse check boss-async-fetch` pitää
mennä läpi.

## Siirtyminen edellisestä vaiheesta

- Pysyy: `logtools.py` ja siinä kuusi uudelleenvientiriviä moduulista `devkit.logs`, `devkit/__init__.py`
  (dokumenttimerkkijono), `devkit/logs.py`, `devkit/cli.py` ja `devkit/__main__.py` alikomentoineen
  `levels`, `services` ja `top`; `devkit/repos.py`, jossa on `@dataclass(frozen=True) class Repo` ja
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` ja
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/report.py`, jonka ensimmäinen
  rivi on `# pyright: strict`; `devkit/api.py`, jossa on `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` ja
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`; `devkit/aio.py`, jossa on
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` ja
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`. Tämän vaiheen
  testit eivät kutsu niitä, ne tarkistavat aiempien vaiheiden testit.
- Uutta: tiedosto `devkit/helpers.py`, jossa on
  `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]`
  ja `@contextmanager def timed(label: str) -> Generator[None]`. Kun lohkosta `with` poistutaan,
  myös poikkeuksen takia, `timed` kirjoittaa stderriin yhden rivin `LABEL took S.SSS s` ja
  rivinvaihdon.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-devkit-helpers --scaffold`
  antaa rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` lisää vain uuden
  tiedoston `devkit/helpers.py` tyngillä, muut tiedostosi pysyvät ennallaan.
