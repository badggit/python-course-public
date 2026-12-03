# Loppuvastus: API-asiakas

Repositorioiden listan antaa nyt sisäinen API eikä tiedosto, eikä 404-vastaus saa käydä
onnistumisesta.

Tämä on projektin `devkit` kahdeksas vaihe: moduuli `devkit/api.py` käyttää API:a
`urllib.request`-moduulin kautta ja muuttaa minkä tahansa pyynnön epäonnistumisen yhdeksi
selkeäksi virheeksi `ApiError`.

## Tehtävä

Kansion `work/devkit/` rakenne tämän vaiheen jälkeen:

```text
work/devkit/
  logtools.py
  devkit/
    __init__.py
    __main__.py
    api.py
    cli.py
    logs.py
    report.py
    repos.py
```

Vaiheiden 1-7 tiedostot pysyvät ennallaan. Uusi tiedosto `devkit/api.py` sisältää:

- `class ApiError(Exception)` - pyyntö ei antanut käyttökelpoista JSON-vastausta;
- `fetch_json(url: str, timeout: float) -> object` - funktio lähettää `GET`-pyynnön
  `urllib.request`-moduulin kautta otsakkeella `Accept: application/json` ja palauttaa jäsennetyn JSON-rungon (`dict`, `list` tai
  muu JSON-arvo). Runko jäsennetään `json.loads`-funktiolla sellaisenaan: se tunnistaa itse
  UTF-8:n, UTF-16:n ja UTF-32:n. Testit lähettävät JSONia UTF-8-muodossa, paitsi `/utf-16`
  (UTF-16 ja BOM), joten ratkaisu, jossa on `body.decode("utf-8")` ennen `json.loads`-kutsua,
  hajoaa tähän vastaukseen: anna `json.loads`-funktiolle itse tavut. Arvoja kuten `NaN` ei
  tarkisteta erikseen. `timeout` ei ole koko pyynnön määräaika: `urllib` rajaa sillä jokaisen
  estävän sokettioperaation odotusaikaa (yhteyden muodostus, jokainen lukeminen), joten palvelin, joka lähettää
  rungon osina alle `timeout`-ajan tauoin, voi venyttää pyynnön yli `timeout`-ajan. `ApiError`
  nostetaan aina lauseella `raise ... from None`: alkuperäinen virhe jää kenttään
  `__context__`, joten koodi voi yhä lukea sen, mutta traceback ei tulosta sitä, koska
  `urllib`-virheen teksti voi toistaa koko osoitteen. Esimerkiksi uudelleenohjaus skeemaan, jota
  `urllib` ei seuraa (`Location: gopher://...?token=...`), antaa `HTTPError`-poikkeuksen 302,
  jonka tekstissä on koko `Location` kyselymerkkijonoineen. Testit odottavat, että `__cause__`
  on `None`, ja tarkistavat tyypin kentästä `__context__`:

  | Milloin | Mitä on kentässä `__context__` |
  |-------|-------------------------|
  | vastauksen tilakoodi on 400 tai enemmän, tai uudelleenohjaus muuhun skeemaan kuin `http`, `https` ja `ftp` (`/redirect-gopher`, `/redirect-file`: `urllib` kieltäytyy seuraamasta sitä koodilla 302); viestissä on tilakoodi omana sananaan, esimerkiksi `GET http://127.0.0.1:8000/missing failed with HTTP 404`, eikä `HTTPError`-poikkeuksen tekstiä | `urllib.error.HTTPError` |
  | runko ei ole JSONia | `json.JSONDecodeError` (se on `ValueError`) |
  | rungon kokonaisluku on yli 4300 numeroa pitkä: `json.loads` muuntaa tällaisen luvun `int`-kutsulla, ja `json.loads(b"1" * 4301)` nostaa oletuksena tavallisen `ValueError`-poikkeuksen eikä `json.JSONDecodeError`-poikkeusta, joten jäsennys nappaa koko `ValueError`-luokan. Desimaaliluku ei osu tähän rajaan: `json.loads("1." + "2" * 4301)` jäsentyy `float`-arvoksi ilman virhettä | `ValueError` |
  | runkoa ei voi dekoodata, esimerkiksi tavu `0xFF` vastauksen `/bad-bytes` merkkijonon sisällä | `UnicodeDecodeError` (se on `ValueError`) |
  | liian syvä sisäkkäisyys, esimerkiksi `b"[" * 200000` | `RecursionError`; se ei ole `ValueError`, joten jäsennys nappaa `(ValueError, RecursionError)` |
  | yhteys katkesi ennen kuin koko `Content-Length`-otsakkeen mukainen runko tuli | `http.client.IncompleteRead` (`http.client.HTTPException`-luokan aliluokka, mutta ei `OSError`) |
  | yhteyttä ei ole (kukaan ei kuuntele porttia) tai palvelin on hiljaa yli `timeout`-ajan | `OSError` (`URLError`, `TimeoutError`) |
  | osoite ei jäsenny: `urllib.parse.urlsplit("file://[")`, tai isäntänimessä on merkki, josta NFKC-normalointi tekee merkin `/`, `?`, `#`, `@` tai `:`, esimerkiksi U+2100 (siitä tulee `a/c`). Tällaisen `ValueError`-poikkeuksen teksti toistaa koko `netloc`-osan yhdessä osan `user:password@` kanssa, joten `ApiError`-poikkeuksen viestissä ei ole alkuperäisen virheen tekstiä: viesti tai traceback ei näytä salasanaa | tyyppiä ei tarkisteta (malliratkaisussa `ValueError`) |
  | uudelleenohjaus tällaiseen osoitteeseen (`Location: http://[`): virhe tulee vasta `opener.open`-kutsun sisällä, joten pyynnön ympärillä oleva `try` nappaa myös `ValueError`-poikkeuksen | `ValueError` |
  | huono portti (`http://127.0.0.1:oops/repos`): `urlsplit` ei itse tarkista porttia, mutta `urlsplit(url).port`-arvon lukeminen nostaa virheen jo ennen pyyntöä, jotta tällainen osoite ei päädy välityspalvelimelle | tyyppiä ei tarkisteta (malliratkaisussa `ValueError`) |
  | polku tai `?`-merkin jälkeinen kyselymerkkijono, jossa on muita kuin ASCII-merkkejä ilman prosenttikoodausta, esimerkiksi `/путь` tai sitova välilyönti U+00A0 lopussa (urllib leikkaa sen hiljaa pois ja lähettäisi `GET /repos`): `fetch_json` koodaa ne jo ennen pyyntöä kutsulla `.encode("ascii")` | `UnicodeEncodeError` |
  | välilyönti tai ohjausmerkki polussa, esimerkiksi `http://127.0.0.1:8000/a b?token=x`: `http.client` nostaa `http.client.InvalidURL`-poikkeuksen, ja sen teksti toistaa koko osoitteen kyselymerkkijonoineen, joten `ApiError`-poikkeuksen viestissä ei ole alkuperäisen virheen tekstiä: viesti tai traceback ei näytä kyselymerkkijonoa | tyyppiä ei tarkisteta (malliratkaisussa `http.client.InvalidURL`) |
  | sarkain `\t` tai rivinvaihto `\n`, `\r` osoitteessa ennen merkkiä `#`, myös fragmentin kanssa, esimerkiksi `/re\tpos#f`: `urlsplit` ja `urldefrag` poistavat nämä merkit hiljaa ja lähettäisivät `GET /repos`, joten `fetch_json` etsii niitä osasta `url.partition("#")[0]` jo ennen pyyntöä | tyyppiä ei tarkisteta (malliratkaisussa `ValueError`) |
  | osoite ei ole `http` eikä `https`, esimerkiksi `file:` | alkuperäistä virhettä ei ole |

  Skeeman tarkistus tarvitaan, koska `urllib` osaa lukea myös paikallisia tiedostoja, eikä
  API-asiakas tarvitse sitä. Se koskee annettua osoitetta: uudelleenohjaukset `urllib` käsittelee
  itse, eikä tämä tarkistus näe niiden osoitteita. Skeema tarkistetaan heti `urlsplit`-kutsun
  jälkeen, ennen porttia, polkua ja kyselymerkkijonoa, joten `fetch_json("file:///путь", 1.0)`
  antaa `ApiError`-poikkeuksen ilman alkuperäistä virhettä. `#`-merkin jälkeistä fragmenttia
  palvelin ei tarvitse: `fetch_json` leikkaa sen pois kutsulla `urllib.parse.urldefrag(url).url` ja
  avaa osoitteen ilman sitä, joten `http://127.0.0.1:PORT/repos#путь` toimii kuten `/repos`, myös
  `http_proxy`-muuttujan välityspalvelimen kautta (välityspalvelin saa pyyntörivillä koko
  osoitteen);
- `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]` - kutsuu
  `fetch_json(f"{base_url}/repos", timeout)` (`base_url`-arvon lopun kauttaviivat jätetään pois)
  ja rakentaa jokaisesta merkinnästä `Repo`-olion metodilla `Repo.from_dict` tiedostosta
  `devkit/repos.py` vastauksen järjestyksessä. Jos vastaus ei ole olio, jossa on avain `"repos"`
  ja sen arvona lista olioita, nostetaan `ApiError`; muoto tarkistetaan koko listalle ennen
  ensimmäistä merkintää, joten `[{}, 1]` ja `[1, {}]` antavat kumpikin `ApiError`-poikkeuksen.
  Merkintä, jonka kentät ovat väärät, antaa `Repo.from_dict`-metodin `ValueError`-poikkeuksen
  sellaisenaan. Repositorioiden nimet ovat yksilöllisiä saman säännön mukaan kuin vaiheen 6
  `load_repos`-funktiossa: toinen repositorio samalla `name`-arvolla antaa `ValueError`-poikkeuksen,
  jossa on sana `name`. `fetch_repos` kutsuu tämän moduulin funktiota `fetch_json`: testi korvaa
  sen tarkistaakseen vastaukset, joissa ei ole listaa `repos`.

Vastaus `/repos` on sama JSON kuin vaiheen 6 repositoriotiedosto:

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

## Miten tarkistat

```sh
uv run pycourse start boss-api-client
uv run pycourse check boss-api-client
uv run pycourse hint boss-api-client
```

Testit käynnistävät paikallisen `http.server`-palvelimen osoitteeseen `127.0.0.1` vapaaseen
porttiin ja antavat sen osoitteen `http://127.0.0.1:PORT`. Testien ajan `no_proxy` ja `NO_PROXY`
ovat `*`, joten ympäristösi välityspalvelin ei saa yhtään pyyntöä; yksi tarkistus poistaa ne ja
tekee testipalvelimesta itsestään välityspalvelimen fragmentilliselle osoitteelle ja osoitteelle,
jossa on huono portti (sen ei pidä päätyä välityspalvelimelle asti). Palvelin vastaa näihin
polkuihin (välityspalvelimen kautta polku otetaan koko osoitteesta):

| Polku | Tila | Content-Type | Runko |
|------|--------|--------------|------|
| `/repos` | 200 | `application/json` | repositorioiden JSON |
| `/missing` | 404 | `application/json` | `{"error": "not found"}` |
| `/broken` | 200 | `text/plain` | `not json` |
| `/bad-bytes` | 200 | `application/json` | `{"note": "` + tavu `0xFF` + `"}` |
| `/list` | 200 | `application/json` | `[1, "два"]` |
| `/null` | 200 | `application/json` | `null` |
| `/utf-16` | 200 | `application/json` | `{"язык": "Python"}` UTF-16-muodossa ja BOM |
| `/truncated` | 200 | `application/json` | `{"repos": [`, jonka `Content-Length` on 20 tavua suurempi, minkä jälkeen yhteys suljetaan |
| `/redirect-bad` | 302 | - | tyhjä, `Location: http://[` |
| `/redirect-gopher` | 302 | - | tyhjä, `Location: gopher://user:...@127.0.0.1/x?token=...` |
| `/redirect-file` | 302 | - | tyhjä, `Location: file:///repos.json?token=...` |
| `/slow` | 200 | `application/json` | `{"ok": true}` 2 s:n kuluttua |

Aikakatkaisun testi kutsuu polkua `/slow` asetuksella `timeout=0.5`, tarkistaa, että yhteys
avataan juuri tällä aikakatkaisulla, ja odottaa `ApiError`-poikkeusta, jonka ketjussa
(`__context__` tai `URLError.reason`) on `TimeoutError`. Näiden kahden uudelleenohjauksen
testit tarkistavat, ettei salasana eikä `token`-arvo ole `ApiError`-poikkeuksen
`traceback.format_exception`-tulosteessa.
Polun `/repos` data on harjoituksen tiedostossa `tests/data/repos.json`. Myös aiempien vaiheiden
tarkistusten `uv run pycourse check boss-log-levels`, `uv run pycourse check boss-log-summary`,
`uv run pycourse check boss-log-pipeline`, `uv run pycourse check boss-devkit-package`,
`uv run pycourse check boss-devkit-cli`, `uv run pycourse check boss-repo-models` ja
`uv run pycourse check boss-typed-devkit` pitää mennä läpi.

## Siirtyminen edellisestä vaiheesta

- Pysyy: `logtools.py` ja siinä kuusi uudelleenvientiriviä moduulista `devkit.logs`,
  `devkit/__init__.py` (dokumenttimerkkijono), `devkit/logs.py`, `devkit/cli.py` ja
  `devkit/__main__.py` alikomennoilla `levels`, `services` ja `top`; `devkit/repos.py`, jossa on
  `@dataclass(frozen=True) class Repo` ja
  `@classmethod from_dict(cls, data: Mapping[str, object]) -> Repo`,
  `load_repos(path: str | Path) -> list[Repo]` ja
  `summarize_repos`; `devkit/report.py`, jonka ensimmäinen rivi on `# pyright: strict`.
- Uutta: tiedosto `devkit/api.py`, jossa on `class ApiError(Exception)`,
  `fetch_json(url: str, timeout: float) -> object` ja
  `fetch_repos(base_url: str, timeout: float = 5.0) -> list[Repo]`.
- Siirrä projektisi itse kansioon `work/devkit/`; `pycourse start boss-api-client --scaffold`
  antaa rungon, jossa on vain tynkiä, eikä koske tiedostoihisi. `start` lisää vain uuden
  tiedoston `devkit/api.py` tyngillä, ja muut tiedostosi pysyvät ennallaan.
