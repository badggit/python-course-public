# Loppuvastus: työkalurekisteri

Pian tiimin tekoälyavustaja kutsuu `devkit`-funktioita itse. Se tarvitsee kuvauksen jokaisesta
työkalusta: nimen, tarkoituksen ja argumentit tyyppeineen. Ja `devkit`-paketin pitää kieltäytyä,
jos avustaja lähetti väärät argumentit, jo ennen funktion kutsua.

Tämä on projektin `devkit` yhdestoista vaihe: moduuli `devkit/toolspec.py`, jossa on
työkalurekisteri. Se lukee funktion allekirjoituksen ja annotaatiot, rakentaa niistä JSON
Schema -henkisen kuvauksen ja tarkistaa kutsun argumentit. Samalla tavalla toimivat MCP SDK ja muut
kehykset, joihin tutustut seuraavassa moduulissa.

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
    toolspec.py
```

Vaiheiden 1-10 tiedostot pysyvät ennallaan. Uudessa tiedostossa `devkit/toolspec.py` on:

- `class ToolError(Exception)` - kutsuvirhe: tuntematon työkalun nimi tai argumentit, jotka eivät
  sille sovi. Se on oma luokkansa, ei luokan `TypeError` aliluokka;
- `json_schema(annotation: object) -> dict[str, object]` - yhden annotaation skeema:
  `str` - `{"type": "string"}`, `bool` - `{"type": "boolean"}`, `int` - `{"type": "integer"}`,
  `float` - `{"type": "number"}`, `list[X]` - `{"type": "array", "items": ...}`, jossa kentässä `items`
  on tyypin `X` skeema, myös sisäkkäiselle `list[list[int]]`. Mikä tahansa muu annotaatio, esimerkiksi `dict[str, int]`,
  `str | None` tai `list[int, str]`, nostaa `TypeError`;
- `tool_schema(func: Callable[..., object]) -> dict[str, object]` - funktion kuvaus, sanakirja,
  jonka avaimet ovat tässä järjestyksessä:
  - `"name"` - `func.__name__`;
  - `"description"` - dokumenttimerkkijono ilman yhteistä sisennystä, kuten `inspect.getdoc(func)` sen antaa, tai
    `""`, jos dokumenttimerkkijonoa ei ole;
  - `"inputSchema"` - `{"type": "object", "properties": {...}, "required": [...]}`. Kohdassa
    `properties` jokainen parametri saa allekirjoituksen järjestyksessä annotaationsa `json_schema`-skeeman, ja
    oletusarvollinen parametri lisäksi avaimen `"default"`, jonka arvo on tämä oletusarvo. Kohdassa `required` ovat
    oletusarvottomien parametrien nimet, myös allekirjoituksen järjestyksessä.

  Vain lajien `POSITIONAL_OR_KEYWORD` ja `KEYWORD_ONLY` parametrit ovat tuettuja: ne voi välittää
  nimellä. Parametri ilman annotaatiota, parametri sopimattomalla annotaatiolla ja muunlajinen
  parametri (`*args`, `**kwargs`, parametri ennen merkkiä `/`) nostavat `TypeError`. Annotaatiot luetaan
  `tool_schema`-kutsun hetkellä eikä `def`-rivillä: annotaatio voi viitata nimeen, joka ilmestyi
  funktion määrittelyn jälkeen. Lue allekirjoitus kutsulla
  `inspect.signature(func, annotation_format=Format.FORWARDREF)` (`Format` tulee moduulista
  `annotationlib`): nimestä, jota ei ole lainkaan, tulee silloin `ForwardRef`, ja sellainenkin
  parametri nostaa `TypeError`-poikkeuksen eikä `NameError`-poikkeusta. Paluuarvon annotaatiota
  (`-> ...`) ei käytetä, eikä puuttuva nimi siinä riko mitään;
- `fits(annotation: object, value: object) -> bool` - sopiiko arvo tuettuun annotaatioon JSONin
  sääntöjen mukaan: `bool` sopii vain tyyppiin `bool` (`True` on Pythonissa `int`, mutta JSONissa
  se ei ole luku), `int` sopii myös tyyppiin `float` (JSONissa on yksi lukutyyppi), `list[X]` hyväksyy vain
  `list`-arvon, jonka jokainen alkio sopii tyyppiin `X`;
- `class ToolRegistry` - työkalurekisteri:
  - `tool[F: Callable[..., object]](self, func: F) -> F` - dekoraattori `@registry.tool`. Se
    rakentaa heti `tool_schema(func)`, joten huono allekirjoitus nostaa `TypeError` rekisteröinnissä, eikä
    silloin rekisteröidä mitään. Toinen työkalu samalla `__name__`-arvolla nostaa `ValueError`,
    ja ensimmäinen jää. Palauttaa itse `func`-funktion, ja funktiota kutsutaan kuten ennenkin.
    Merkintä `[F: Callable[..., object]]` on tyyppiparametri, jolla on yläraja: `F` voi olla
    vain kutsuttava olio, ja sama `F` argumentissa ja tuloksessa säilyttää pyrightille
    koristellun funktion tarkan allekirjoituksen;
  - `schemas(self) -> list[dict[str, object]]` - kaikkien työkalujen kuvaukset rekisteröinnin
    järjestyksessä. Jokainen rekisteri säilyttää omat työkalunsa;
  - `call(self, name: str, arguments: Mapping[str, object]) -> object` - kutsuu työkalua
    nimetyillä argumenteilla ja palauttaa sen tuloksen. Puuttuvat valinnaiset argumentit
    saavat oletusarvonsa. Tuntematon työkalun nimi, puuttuva pakollinen argumentti,
    ylimääräinen argumentti ja arvo, joka ei `fits`-funktion mukaan sovi annotaatioon, nostavat
    `ToolError`, eikä työkalua silloin kutsuta lainkaan.

```python
registry = ToolRegistry()


@registry.tool
def rank_services(text: str, level: str, limit: int = 3) -> list[str]:
    """Rank the services by the number of records."""
    ...


registry.schemas()[0]["inputSchema"]
# {'type': 'object', 'properties': {'text': {'type': 'string'}, 'level': {'type': 'string'},
#  'limit': {'type': 'integer', 'default': 3}}, 'required': ['text', 'level']}
registry.call("rank_services", {"text": "", "level": "ERROR", "limit": "2"})
# ToolError
```

## Miten tarkistat

```sh
uv run pycourse start boss-tool-registry
uv run pycourse check boss-tool-registry
uv run pycourse hint boss-tool-registry
```

Testit rekisteröivät omia funktioitaan ja olion metodin, vertaavat kuvauksia kokonaisuudessaan,
avainten järjestys mukaan lukien, ja rakentavat kuvauksen oikeasta funktiosta `top_services`
tiedostosta `devkit/logs.py`. Metodia `call` varten testit välittävät työkalulle, joka kirjaa
kutsunsa, puuttuvia, ylimääräisiä ja tyypiltään vääriä argumentteja ja tarkistavat, ettei sitä
kutsuttu kertaakaan.

Myös aiempien vaiheiden tarkistusten `uv run pycourse check boss-log-levels`,
`uv run pycourse check boss-log-summary`, `uv run pycourse check boss-log-pipeline`,
`uv run pycourse check boss-devkit-package`, `uv run pycourse check boss-devkit-cli`,
`uv run pycourse check boss-repo-models`, `uv run pycourse check boss-typed-devkit`,
`uv run pycourse check boss-api-client`, `uv run pycourse check boss-async-fetch` ja
`uv run pycourse check boss-devkit-helpers` pitää mennä läpi.

## Siirtyminen edellisestä vaiheesta

- Pysyy: `devkit/logs.py`, jossa on
  `top_services(text: str, level: str, limit: int = 3) -> list[tuple[str, int]]` - tämän vaiheen
  testit rakentavat sen kuvauksen. Muun tarkistavat aiempien vaiheiden testit: `logtools.py` ja siinä kuusi
  uudelleenvientiriviä moduulista `devkit.logs`, `devkit/__init__.py` (dokumenttimerkkijono), `devkit/cli.py` ja
  `devkit/__main__.py` alikomentoineen `levels`, `services` ja `top`; `devkit/repos.py`, jossa on
  `@dataclass(frozen=True) class Repo` ja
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
  ja `@contextmanager def timed(label: str) -> Generator[None]`.
- Uutta: tiedosto `devkit/toolspec.py`, jossa on `class ToolError(Exception)`,
  `json_schema(annotation: object) -> dict[str, object]`,
  `tool_schema(func: Callable[..., object]) -> dict[str, object]`,
  `fits(annotation: object, value: object) -> bool` ja `class ToolRegistry` metodeineen
  `tool[F: Callable[..., object]](self, func: F) -> F`,
  `schemas(self) -> list[dict[str, object]]` ja
  `call(self, name: str, arguments: Mapping[str, object]) -> object`.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-tool-registry --scaffold`
  antaa rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` lisää vain uuden
  tiedoston `devkit/toolspec.py` tyngillä, muut tiedostosi pysyvät ennallaan.
