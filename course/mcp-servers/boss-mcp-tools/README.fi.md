# Loppuvastus: ensimmäinen työkalu

Tiimin tekoälyavustaja osaa kutsua työkaluja MCP:n kautta, mutta `devkit` osaa toistaiseksi puhua
vain ihmisen kanssa päätteellä. Päivystäjä haluaa kysyä avustajalta "montako virhettä tässä
lokissa on?" ja saada vastauksen samalta koodilta, joka laskee tasot komennossa
`python -m devkit levels FILE`.

Tämä on projektin `devkit` kahdestoista vaihe: moduuli `devkit/server.py`, jossa on MCP-palvelin ja
sen ensimmäinen työkalu `log_levels`. Tällä vaiheella ei ole pytest-testejä: tarkistuksen tekee
oikea MCP-asiakas, joka käynnistää palvelimesi ja kutsuu työkalua.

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
    server.py
    toolspec.py
```

Vaiheiden 1-11 tiedostot pysyvät ennallaan. Uusi tiedosto `devkit/server.py`:

- luo palvelimen `server = MCPServer("devkit")` (`from mcp.server.mcpserver import MCPServer`)
  ja käynnistää sen lohkossa `if __name__ == "__main__":` kutsulla `server.run()`. Ilman
  argumentteja `run()` puhuu stdion kautta: protokollan viestit tulevat stdin-virrasta ja menevät
  stdout-virtaan. Palvelin käynnistetään komennolla `python -m devkit.server` kansiosta
  `work/devkit/`;
- määrittelee työkalun `@server.tool() def log_levels(text: str) -> dict[str, int]`. Se
  palauttaa `count_levels(text)` moduulista `devkit.logs`: aina neljä avainta `DEBUG`, `INFO`,
  `WARN` ja `ERROR`, ja taso ilman merkintöjä antaa `0`. Rivejä, jotka eivät ole merkintöjä
  (tyhjät, `#`-kommentit, tuntematon taso, alle viisi kenttää), ei lasketa, kuten vaiheessa 1.

SDK rakentaa työkalun kuvauksen funktion koodista: työkalun nimi on funktion nimi, kuvaus on sen
dokumenttimerkkijono, argumenttien skeema tulee annotaatiosta `text: str` (olio, jolla on
pakollinen merkkijonokenttä `text`), tuloksen skeema (`outputSchema`) annotaatiosta
`-> dict[str, int]`. Vastauksessa on kaksi osaa: `content`, jossa on teksti, ja
`structuredContent`, jossa on itse arvo. Paluuarvon annotaatio on pakollinen: vain sen kanssa SDK
antaa työkalulle `outputSchema`-skeeman ja täyttää `structuredContent`-kentän. Tässä harjoituksessa
`log_levels` palauttaa tavallisen `dict`-arvon; annotaatiosta `-> dict[str, int]` SDK rakentaa
`outputSchema`-skeeman ja laittaa tämän sanakirjan itse `structuredContent`-kenttään, esimerkiksi
`{"DEBUG": 0, "INFO": 2, "WARN": 1, "ERROR": 0}`. Kääre
`{"result": value}` on myös `structuredContent`-kentän sääntö, ja se riippuu annotaatiosta:
mcp 2.3.0:ssa työkalu, joka palauttaa `["abc"]` ilman paluuarvon annotaatiota, antaa tekstin `abc`
eikä anna `structuredContent`-kenttää lainkaan, ja annotaatiolla `-> list[str]` se antaa
`structuredContent`-arvon `{"result": ["abc"]}`. Tässä vaiheessa listoja ei ole. Tämän vaiheen
tarkistus hyväksyy myös JSONin tekstiosasta, joten se ei huomaa unohtunutta annotaatiota; sen
huomaavat vaiheen 13 testit, jotka lukevat vain kenttiä `structuredContent` ja `outputSchema`.

Palvelimen stdout on protokollan kanava. Kun palvelin on käynnissä, SDK ohjaa prosessin
stdout-kuvaajan stderr-virtaan ja palauttaa sen paikalleen lopetettaessa. Se, minne `print()`-kutsun
teksti menee, ratkeaa sillä hetkellä, kun `sys.stdout`-puskuri kirjoitetaan kuvaajaan, ei kutsun
hetkellä. Tarkistus käynnistää palvelimen muuttujalla `PYTHONUNBUFFERED=1`, joten jokainen `print()`
kirjoitetaan heti: `print()` moduulin tuonnin aikana, ennen kutsua `server.run()`, menee protokollan
kanavaan, asiakas lukee sen rikkinäisenä viestinä, ja tarkistus pysähtyy siihen; `print()`
työkalun sisällä menee stderr-virtaan, ei riko protokollaa, mutta ei myöskään päädy työkalun
vastaukseen. Tavallisella putkella ilman tätä muuttujaa stdout puskuroidaan lohkoittain, ja kuva on
toinen: ennen kutsua `server.run()` tulostettu rivi voi mennä stderr-virtaan, jos puskuri
tyhjennetään palvelimen ollessa käynnissä, ja työkalun rivi voi päätyä stdout-virtaan lopetuksessa,
kun kuvaaja on jo palautettu. Siksi kirjoita virheenjäljitystuloste `sys.stderr`-virtaan erikseen
(vaiheen 10 `timed` tekee juuri niin): näin se toimii samoin, käynnistettiinpä palvelin miten
tahansa.

## Miten tarkistat

```sh
uv run pycourse start boss-mcp-tools
uv run pycourse check boss-mcp-tools
uv run pycourse hint boss-mcp-tools
```

`pycourse check` käynnistää komennon `python -m devkit.server` kansiossa `work/devkit/`, käy läpi
MCP:n alustuksen, etsii työkalua `log_levels` työkalujen listasta ja kutsuu sitä usealla lokilla
argumentilla `{"text": "..."}`. Jokaista tulosta verrataan odotettuun JSON-olioon kokonaisuutena:
avaimet, arvot ja tyypit (`0` ja `false` ovat eri arvoja). Lokien joukossa on loki, jossa ovat
kaikki tasot, loki, josta puuttuu yksi taso, ja loki, jossa on vain tyhjiä ja sopimattomia rivejä.

Myös aiempien vaiheiden tarkistusten `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client`, `uv run pycourse check boss-async-fetch`,
`uv run pycourse check boss-devkit-helpers` ja `uv run pycourse check boss-tool-registry` pitää
mennä läpi.

## Siirtyminen edellisestä vaiheesta

- Pysyy: `devkit/logs.py`, jossa on `count_levels(text: str) -> dict[str, int]` - tämän vaiheen
  työkalu palauttaa sen tuloksen. Muun tarkistavat aiempien vaiheiden testit: `logtools.py` ja siinä
  kuusi uudelleenvientiriviä moduulista `devkit.logs`, `devkit/__init__.py` (dokumenttimerkkijono),
  `devkit/cli.py` ja `devkit/__main__.py` alikomentoineen `levels`, `services` ja `top`;
  `devkit/repos.py`, jossa on `@dataclass(frozen=True) class Repo` ja
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` ja
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/report.py`, jonka ensimmäinen
  rivi on `# pyright: strict`; `devkit/api.py`, jossa on `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` ja
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`; `devkit/aio.py`, jossa on
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` ja
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`;
  `devkit/helpers.py`, jossa on
  `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]`
  ja `@contextmanager def timed(label: str) -> Generator[None]`;
  `devkit/toolspec.py`, jossa on `class ToolError(Exception)`,
  `tool_schema(func: Callable[..., object]) -> dict[str, object]` ja `class ToolRegistry`.
- Uutta: tiedosto `devkit/server.py`, jossa on `server = MCPServer("devkit")`,
  `@server.tool() def log_levels(text: str) -> dict[str, int]` ja käynnistys `server.run()`
  lohkossa `if __name__ == "__main__":`; käynnistyskomento `python -m devkit.server`.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-mcp-tools --scaffold` antaa
  rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` lisää vain uuden tiedoston
  `devkit/server.py`: siinä on jo tyhjän palvelimen käynnistys ilman työkaluja, ja muut tiedostosi
  pysyvät ennallaan.
