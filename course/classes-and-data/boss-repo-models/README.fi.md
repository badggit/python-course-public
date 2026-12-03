# Loppuvastus: repositorioiden mallit

Tiimi tarvitsee yhteenvedon lokien lisäksi myös repositorioista: montako elävää projektia
kullakin kielellä on.

Tämä on projektin `devkit` kuudes vaihe: JSON-tiedoston repositorioluettelosta tulee
muuttumattomia `Repo`-olioita, ja niistä lasketaan yhteenveto.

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
    repos.py
```

Vaiheiden 1-5 tiedostot pysyvät ennallaan. Uusi tiedosto `devkit/repos.py` sisältää:

- `@dataclass(frozen=True) class Repo`, jonka kentät ovat tässä järjestyksessä ja ilman
  oletusarvoja: `name: str`, `language: str`, `stars: int`, `archived: bool`,
  `topics: tuple[str, ...]`. Valmiin olion kentän sijoitus tai poisto nostaa
  `dataclasses.FrozenInstanceError`-poikkeuksen;
- `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo` - rakentaa `Repo`-olion
  yhdestä JSON-oliosta (mikä tahansa `Mapping` käy, ei vain `dict`) kutsulla `cls(...)`, joten
  aliluokan `TaggedRepo` kutsu `TaggedRepo.from_dict(...)` palauttaa `TaggedRepo`-olion. Se
  tarkistaa kentät:
  - `name` ja `language` ovat ei-tyhjiä merkkijonoja;
  - `stars` on kokonaisluku `>= 0`; `True` ja `False` eivät käy, vaikka `bool` on `int`-luokan
    aliluokka; `7.0` ja `"7"` eivät myöskään käy;
  - `archived` on `bool` (`0` ja `"false"` eivät käy);
  - `topics` on merkkijonojen lista (`list`), ja `Repo`-oliossa siitä tulee `tuple`, jossa ovat
    samat merkkijonot samassa järjestyksessä; merkkijono, monikko tai lista, jossa on jokin muu kuin
    merkkijono, eivät käy;
  - ylimääräiset avaimet ohitetaan.

  Puuttuva avain tai arvo, joka ei läpäise kenttänsä tarkistusta, on `ValueError`, jonka viestissä on avaimen nimi
  erillisenä sanana, esimerkiksi `missing key 'stars'` tai
  `key 'stars' must be an int >= 0`. Älä laita itse arvoa viestiin: yli 4300 numeron luvun `repr`
  (oletusraja, sen muuttaa `sys.set_int_max_str_digits` tai `PYTHONINTMAXSTRDIGITS`, ja `0` poistaa
  sen) nostaa itse `ValueError`-poikkeuksen ilman avaimen nimeä (tämä koskee valmista `int`-arvoa,
  joka välitetään `from_dict`-metodille; tiedostosta sellainen luku ei oletusrajalla tule, katso
  `load_repos`; kutsun `sys.set_int_max_str_digits(0)` jälkeen `json.loads` palauttaa sen ja se
  päätyy `from_dict`-metodille). Tarkkaa tekstiä ei tarkisteta, vain avaimen nimi;
- `@property is_active(self) -> bool` - `not self.archived`; tämä on ominaisuus eikä metodi:
  `repo.is_active` ilman sulkeita antaa `True` tai `False`;
- `load_repos(path: str | Path) -> list[Repo]` - lukee JSONin UTF-8-koodauksella ja palauttaa
  repositoriot tiedoston järjestyksessä. Ylin taso on olio, jossa on avain `"repos"`, ja sen arvo on
  lista repositorio-olioita. Muu muoto (lista ylimmällä tasolla, ei avainta `"repos"`, listan
  alkio, joka ei ole olio) on `ValueError`, jonka viestissä on sana `repos`; muoto tarkistetaan
  koko listalle ennen ensimmäistä merkintää, joten `[{}, 1]` ja `[1, {}]` antavat molemmat tämän
  virheen; kaksi repositoriota samalla `name`-arvolla on `ValueError`, jossa on sana `name`.
  Tiedoston lukuvirheet (`OSError`) ja JSONin jäsennysvirheet (`json.JSONDecodeError`) menevät
  läpi sellaisinaan. Yli 4300 numeron kokonaisluku tiedostossa ei pääse `from_dict`-metodille asti:
  `json.loads` hylkää sen oletuksena itse tavallisella `ValueError`-poikkeuksella ilman sanaa
  `stars`;
- `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]` - aktiivisten repositorioiden määrä
  kullakin kielellä. Avaimet ovat aakkosjärjestyksessä (`sorted` merkkijonon mukaan, kirjainkoko
  huomioiden), arvot ovat `int`. Kieli, jonka kaikki repositoriot ovat arkistossa, ei päädy
  yhteenvetoon. Mikä tahansa `Iterable` käy, myös generaattori.

Tiedoston muoto:

```json
{
  "repos": [
    {
      "name": "log-shipper",
      "language": "Python",
      "stars": 42,
      "archived": false,
      "topics": ["logs", "cli"]
    }
  ]
}
```

Jos tiedostossa on esimerkiksi kaksi aktiivista Python-repositoriota, yksi arkistoitu
Python-repositorio, yksi arkistoitu Go-repositorio sekä yksi aktiivinen Rust- ja yksi aktiivinen
TypeScript-repositorio, `summarize_repos(load_repos(path))` palauttaa
`{"Python": 2, "Rust": 1, "TypeScript": 1}`.

## Miten tarkistat

```sh
uv run pycourse start boss-repo-models
uv run pycourse check boss-repo-models
uv run pycourse hint boss-repo-models
```

Testit lataavat tiedoston `work/devkit/devkit/repos.py` ja kutsuvat sen funktioita suoraan;
esimerkkidata on harjoituksen tiedostossa `tests/data/repos.json`. Myös aiempien vaiheiden
tarkistusten `uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline`, `uv run pycourse check boss-devkit-package` ja
`uv run pycourse check boss-devkit-cli` on mentävä läpi.

## Siirtyminen edellisestä vaiheesta

- Pysyy: `logtools.py` ja siinä kuusi uudelleenvientiriviä moduulista `devkit.logs`,
  `devkit/__init__.py` (dokumenttimerkkijono), `devkit/logs.py` ja siinä `LEVELS` sekä vaiheiden
  1-3 funktiot, `devkit/cli.py` ja siinä `class DevkitError(Exception)`,
  `read_log(path: str | Path) -> str` ja `main(argv: list[str] | None = None) -> int`,
  `devkit/__main__.py` ja siinä `from devkit.cli import main as main` ja
  `if __name__ == "__main__": raise SystemExit(main())`; alikomennot `levels FILE`,
  `services FILE` ja `top FILE --level LEVEL [--limit N]` samalla tulosteella ja paluukoodeilla
  0, 1 ja 2.
- Uutta: tiedosto `devkit/repos.py`, jossa on `@dataclass(frozen=True) class Repo` (kentät
  `name: str`, `language: str`, `stars: int`, `archived: bool`, `topics: tuple[str, ...]`),
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `@property is_active(self) -> bool`, `load_repos(path: str | Path) -> list[Repo]` ja
  `summarize_repos(repos: Iterable[Repo]) -> dict[str, int]`.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-repo-models --scaffold`
  antaa rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` lisää vain uuden
  tiedoston `devkit/repos.py` tyngillä, ja muut tiedostosi pysyvät ennallaan.
