# Loppuvastus: koko paketti

Tiimin avustaja laskee jo lokitasoja työkalulla `log_levels`. Nyt päivystäjä haluaa antaa
tiimille `devkit`-työkalun kokonaisena: yhden projektin, jonka kuvaus on tiedostossa
`pyproject.toml`, kaksi käynnistyskomentoa ja palvelimen, jonka kautta avustaja voi käyttää kaikkia
työkaluja. Avustaja voi laskea lokitasojen määrät, hakea palvelukohtaisen yhteenvedon, löytää
eniten lokimerkintöjä tuottavat palvelut ja hakea yhteenvedon repositorioista.

Tämä on `devkit`-projektin kolmastoista ja viimeinen vaihe: tiedosto `pyproject.toml`, funktio
`main()` tiedostossa `devkit/server.py` ja kolme uutta palvelimen työkalua.

## Tehtävä

Kansion `work/devkit/` rakenne tämän vaiheen jälkeen:

```text
work/devkit/
  pyproject.toml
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

Vaiheiden 1-11 tiedostot pysyvät ennallaan. Kansion `work/devkit/` juuressa on jo
`pyproject.toml`, jossa on taulukko `[project]`. Kokoa tämä tiedosto loppuun, TOMLin kirjoitat
itse:

- `[project]` - pakolliset kentät `name = "devkit"`, `version = "1.0.0"` ja
  `requires-python = ">=3.15"`, kuten valmiissa tiedostossa; muita metatietoja (esimerkiksi
  `description`) saa lisätä;
- `[project.scripts]` - täsmälleen kaksi käynnistyskohtaa: komento `devkit` kutsuu funktiota
  `main` moduulista `devkit.cli`, komento `devkit-server` kutsuu funktiota `main` moduulista
  `devkit.server`; kunkin merkinnän arvo on merkkijono muotoa `"module:function"`;
- `[tool.devkit.server]` - avain `tools`, merkkijonolista palvelimen työkalujen nimistä täsmälleen
  tässä järjestyksessä: `log_levels`, `service_summary`, `top_services`, `repo_summary`.

Käynnistyskohtien esittely ei ole sama asia kuin komentojen asennus. npm:ssä kansiossa
`node_modules/.bin` ovat paikallisesti asennettujen riippuvuuksien komennot, ja ne ajetaan
komennolla `npm run` tai `npm exec`; pelkkä `npm install` paketin juuressa ei pane sinne tämän
saman paketin kentän `bin` komentoja. Pythonissa komennot luo paketin asentaja: se panee ne
ympäristön skriptikansioon, esimerkiksi `.venv/bin`, ja nimellä ne käynnistyvät vain, kun tämä
kansio on muuttujassa `PATH` (esimerkiksi ympäristön aktivoinnin jälkeen). Tässä vaiheessa mitään
ei tarvitse asentaa: tarkistus kutsuu itse Python-funktiota, joka on nimetty kohdassa
`devkit-server`. Tällä tiedostolla `pyproject.toml` komento `uv run devkit-server` ei toimi: ilman
taulukkoa `[build-system]` uv ei asenna projektia pakettina eikä luo komentoja. Jotta voit ajaa
komennon `devkit-server` toisessa ympäristössä, sinne pitää asentaa itse paketti ja MCP SDK
(`mcp`), muuten komentoa ei ole tai palvelimen tuonti kaatuu.

Vielä yksi seuraus: `uv run` kansion `work/devkit/` sisällä löytää nyt tämän `pyproject.toml`-tiedoston
ja luo sinne uuden tyhjän ympäristön ilman paketin riippuvuuksia. Siksi aiempien vaiheiden
komennot kansiosta `work/devkit/` kulkevat komennon `uv run --project ../..` kautta (paketin
ympäristö), ja komennot `uv run pycourse ...` ajetaan paketin juuresta.

Tiedostoon `devkit/server.py` vaiheen 12 työkalun `log_levels` rinnalle tulevat:

- `def main() -> None` - käynnistää palvelimen kutsulla `server.run()` (stdio). Lohko
  `if __name__ == "__main__":` voi kutsua funktiota `main()` tai `server.run()`;
- `@server.tool() def service_summary(text: str) -> dict[str, dict[str, int]]` - palauttaa
  `summarize_by_service(text)` moduulista `devkit.logs`: palvelut aakkosjärjestyksessä, kullakin
  neljä tasoa;
- `@server.tool() def top_services(text: str, level: str, limit: int = 3) -> list[str]` -
  enintään `limit` palvelun nimet, joilla on eniten tason `level` merkintöjä, samassa
  järjestyksessä kuin `top_services(text, level, limit)` moduulista `devkit.logs` (enemmän
  merkintöjä ensin, tasatilanteessa aakkosjärjestys), ilman lukuja. Argumentin `limit` voi jättää
  pois, silloin se on 3;
- `@server.tool() def repo_summary(repos_json: str) -> dict[str, int]` - `repos_json` on
  merkkijono, jossa on olion `{"repos": [...]}` JSON-teksti vaiheen 6 muodossa (ei itse olio).
  Työkalu jäsentää sen, rakentaa jokaisesta merkinnästä `Repo`-olion funktion `load_repos`
  sääntöjen mukaan ja palauttaa `summarize_repos(...)`: aktiivisten repositorioiden määrän
  kielittäin, kielet aakkosjärjestyksessä. Jos kaikki repositoriot on arkistoitu, tulos on tyhjä
  olio `{}`. Toistuva nimi nostaa funktion `load_repos` tapaan `ValueError`-poikkeuksen: SDK tekee
  siitä työkalun vastauksen, jossa on `isError: true`.

Miten tulokset tulevat asiakkaalle: `dict[str, int]` ja `dict[str, dict[str, int]]` tavallisena
JSON-oliona, kun taas työkalun `top_services` listan SDK käärii olioksi `{"result": [...]}`,
esimerkiksi `{"result": ["api", "auth"]}`. Argumenttien skeemat SDK rakentaa annotaatioista:
työkalulla `top_services` parametrit `text` ja `level` ovat pakollisia, ja parametrilla `limit` on
skeemassa oletusarvo 3.

## Miten tarkistat

```sh
uv run pycourse start boss-devkit-final
uv run pycourse check boss-devkit-final
uv run pycourse hint boss-devkit-final
```

Tarkistus etenee kahdessa vaiheessa. Ensin pytest: testit lukevat tiedoston `pyproject.toml`
moduulilla `tomllib`, käynnistävät komennon `python -m devkit.server` kansiossa `work/devkit/`
erillisenä prosessina ja puhuvat sen kanssa stdion kautta itse, ilman SDK:ta: jokainen JSON-RPC-viesti
on yksi JSON-rivi. Ne käyvät läpi MCP:n alustuksen, pyytävät työkalujen listan ja kutsuvat
työkaluja `log_levels`, `service_summary`, `top_services` eri `limit`-arvoilla ja `repo_summary`.
Työkalulle `repo_summary` testit tarkistavat avainten järjestyksen kahdella aktiivisella
repositoriolla sekä vastauksen, jossa on `isError`, toistuvalle nimelle ja arvolle
`"stars": true`; arkistoitujen repositorioiden käsittelyn tarkistavat toisen vaiheen MCP-tapaukset.
Vielä yksi käynnistys tehdään käynnistyskohdan `devkit-server` kautta: testi ottaa tiedostosta
`pyproject.toml` merkkijonon `"devkit.server:main"`, kutsuu tätä funktiota ilman argumentteja
erillisessä prosessissa ja odottaa vastausta alustukseen, joten funktion `main()` on pakko
käynnistää palvelin. Testit lukevat kentän `structuredContent` - tuloksen SDK:n käsittelyn jälkeen -
ja vertaavat laskureita yhdessä JSON-tyypin kanssa. Annotaatiolla `-> dict[str, int]` SDK
(mcp 2.3.0) muuntaa arvot itse: `{"x": True}` antaa kentässä `structuredContent` arvon `{"x": 1}`,
mutta vastauksen tekstiosassa `true`. Jokainen vastauksen luku odottaa enintään 20 sekuntia, ja
palvelinprosessin testit lopettavat aina itse. Jos palvelimen poistuttua sen stdout tai stderr ei
sulkeudu 20 sekunnissa (ne pitää auki lapsiprosessi, jonka palvelin käynnisti), testi epäonnistuu.
Mikä tahansa stdoutin rivi, joka ei ole JSON-RPC-viesti, on virhe: palvelimen stdout pysyy
protokollan kanavana. Sitten, jos testit menivät läpi, oikea MCP-asiakas kutsuu työkalua
`repo_summary` useilla repositoriolistoilla ja vertaa tulosta odotettuun JSON-olioon kokonaisena.

Aiempien vaiheiden tarkistusten `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client`, `uv run pycourse check boss-async-fetch`,
`uv run pycourse check boss-devkit-helpers`, `uv run pycourse check boss-tool-registry` ja
`uv run pycourse check boss-mcp-tools` pitää myös mennä läpi.

## Siirtyminen edellisestä vaiheesta

- Pysyy: `devkit/server.py`, jossa on `server = MCPServer("devkit")` ja
  `@server.tool() def log_levels(text: str) -> dict[str, int]`; `devkit/logs.py`, jossa on
  `count_levels(text: str) -> dict[str, int]`,
  `summarize_by_service(text: str) -> dict[str, dict[str, int]]` ja
  `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]`;
  `devkit/repos.py`, jossa on `@dataclass(frozen=True) class Repo` ja
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` ja
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`; `devkit/cli.py`, jossa on
  `main(argv: list[str] | None = None) -> int` - siihen osoittaa käynnistyskohta `devkit`.
  Muun tarkistavat aiempien vaiheiden testit: `logtools.py` ja siinä kuusi uudelleenvientiriviä
  moduulista `devkit.logs`, `devkit/__init__.py` (docstring), `devkit/__main__.py` ja
  alikomennot `levels`, `services` ja `top`; `devkit/report.py`, jonka ensimmäinen rivi on
  `# pyright: strict`; `devkit/api.py`, jossa on `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` ja
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`; `devkit/aio.py`, jossa on
  `async def fetch_all(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]` ja
  `fetch_all_sync(urls: Sequence[str], *, limit: int, timeout: float) -> list[object]`;
  `devkit/helpers.py`, jossa on
  `def retry[**P, R](times: int, *, exceptions: tuple[type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]`
  ja `@contextmanager def timed(label: str) -> Generator[None]`;
  `devkit/toolspec.py`, jossa on `class ToolError(Exception)`,
  `tool_schema(func: Callable[..., object]) -> dict[str, object]` ja `class ToolRegistry`.
- Uutta: tiedosto `pyproject.toml`, jossa ovat taulukot `[project]`, `[project.scripts]` ja
  `[tool.devkit.server]` (sisältö yllä); tiedostossa `devkit/server.py` - `def main() -> None`,
  `@server.tool() def service_summary(text: str) -> dict[str, dict[str, int]]`,
  `@server.tool() def top_services(text: str, level: str, limit: int = 3) -> list[str]` ja
  `@server.tool() def repo_summary(repos_json: str) -> dict[str, int]`. Vastauksen kentässä
  `structuredContent` työkalu `top_services` tulee muodossa `{"result": [...]}` ja kolme muuta
  työkalua tavallisina JSON-olioina.
- Siirrä projektisi kansioon `work/devkit/` itse; `pycourse start boss-devkit-final --scaffold`
  antaa rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` lisää vain uuden tiedoston
  `pyproject.toml`, jossa on toistaiseksi vain taulukko `[project]`; oma `devkit/server.py`-tiedostosi
  ja muut tiedostot pysyvät ennallaan.
