# Python-kurssin työkalupakki

Python-kurssin harjoitusten paikallinen tarkistus. Kirjoitat koodia kansioon `work/`, työkalupakki
tarkistaa sen Macillasi (tai Linuxissa) CPython 3.15:llä, ja hyväksytyt tarkistukset näkyvät
kurssisivuston taitokartalla, kun olet yhdistänyt tämän laitteen.

Muut kielet: [English](README.md), [Русский](README.ru.md).

## Asennus

Tarvitset [uv](https://docs.astral.sh/uv/):n version 0.13.1 tai uudemman sekä gitin. Bossi
`boss-typed-devkit` tarvitsee lisäksi [Node.js](https://nodejs.org/):n (komento `node`
PATH-polulla): se ajaa pyrightin, ja ilman komentoa `node` sen tarkistus kaatuu viestiin
`Node.js is required for this boss`.
Työkalupakin kansiossa:

```sh
uv sync
uv run pycourse doctor
```

`uv sync` asentaa tarvittaessa Python 3.15:n ja työkalupakin riippuvuudet. `doctor` tulostaa
`ok`-rivit Pythonille, kurssin indeksitiedostolle (`course/index.json`), harjoituskansioille ja
importeille; puuttuva git on vain varoitus. Git tarkistetaan ajamalla `git --version`, joten myös
macOSin tynkä, joka vain tarjoaa kehitystyökalujen asennusta, antaa tämän varoituksen. Komennoille
`check`, `link` ja `send` tällainen git, joka löytyy mutta ei toimi, on enemmän kuin varoitus: ne
pysähtyvät koodiin 4 eivätkä lähetä mitään, koska työkalupakki ei voi varmistaa, ettei avain ole
repositoriossa (katso "Laitteen yhdistäminen"). Jos gitiä ei ole lainkaan, ne toimivat ilman tätä
tarkistusta. Lisäksi `doctor` näyttää työkalupakin asetuskansion (katso "Laitteen yhdistäminen")
ja työkalupakin tiedostot siinä; jos kansiota ei voi käyttää (suhteellinen `PYCOURSE_HOME` tai
tiedosto jonkin polun kansion paikalla), doctor tekee silti muut tarkistukset ja tulostaa
kansiosta `fail`-rivin. Se tulostaa `fail`-rivin ja päättyy koodiin 4 myös silloin, kun
työkalupakki ei voi kirjoittaa asetuskansioon tai luoda sitä lähimpään olemassa olevaan
yläkansioon.

## Kieli

Kunnes valitset kielen, viestit noudattavat `LANG`-muuttujaa. Tallenna valinta (`ru`, `en` tai
`fi`) näin:

```sh
uv run pycourse lang fi
```

Yksittäistä suorituskertaa varten laita `--lang` ennen komentoa:

```sh
uv run pycourse --lang fi status
```

`--lang` menee kaiken edelle, sitten `PYCOURSE_LANG`-muuttuja, sitten tallennettu valinta ja
lopuksi `LANG`.

## Ensimmäinen tarkistus muutamassa minuutissa

```sh
uv run pycourse start log-first-line
# muokkaa tiedostoja kansiossa work/log-first-line/
uv run pycourse check log-first-line
```

`start` kopioi aloitustiedostot harjoituksen työkansioon (tässä `work/log-first-line/`) eikä
koskaan korvaa omia tiedostojasi. Tehtävänanto on harjoituksen kansiossa `course/`-kansion alla;
`uv run pycourse where HARJOITUKSEN_ID` näyttää tehtävätiedoston polun omalla kielelläsi tai
venäjänkielisen `README.ru.md`-tiedoston, jos käännöstä ei vielä ole. Kun tarkistus ei mene läpi,
työkalupakki tulostaa rivin `reason: ...` (esimerkiksi `tests-failed` tai `work-missing`) ja
selityksen.

Joillakin bosseilla on `scaffold/`: `uv run pycourse start HARJOITUKSEN_ID --scaffold` kopioi
bossin aloitustiedostot uudelleen sen kansioon `work/`-kansiossa. Kuten `start`, se ei koskaan
korvaa jo olemassa olevaa tiedostoa, joten se palauttaa vain poistamasi tiedostot; jos haluat
aloittaa tiedoston alusta, poista se ensin.

## Työskentely ennen yhdistämistä

Et tarvitse tiliä aloittaaksesi. Hyväksytty tarkistus tallennetaan tälle tietokoneelle ja odottaa
paikallisessa jonossa; kustakin harjoituksesta tallennetaan yksi läpäisy päivässä, ja saman päivän
uusinnasta tulee vain ilmoitus. `uv run pycourse status` näyttää tulokset, jonon ja yhdistämisen
tilan. Kun yhdistät laitteen myöhemmin, tallennetut tulokset lähetetään samoilla tunnisteilla,
joten mitään ei lasketa kahdesti. Lähetä tulokset 72 tunnin sisällä, jotta päiväputkesi säilyy:
niin kauan kuin palvelinta ei ole määritetty tai laitetta ei ole yhdistetty, `check` ja `status`
varoittavat yli 48 tuntia vanhoista tuloksista.

## Laitteen yhdistäminen

1. Avaa kurssisivustolla profiilisi ja luo laiteavain (se alkaa `pcdk_`). Sivusto näyttää sen vain
   kerran.
2. Suorita `uv run pycourse link`. Liitä avain pyydettäessä. Avainta ei näytetä näytöllä, eikä sitä
   hyväksytä komennon argumenttina. Voit myös ohjata sen putkella, esimerkiksi
   `pbpaste | uv run pycourse link`.
3. Työkalupakki tulostaa GitHub-käyttäjänimesi ja lähettää jonon. Sen jälkeen hyväksytyt
   tarkistukset lähetetään heti `check`-komennon jälkeen; `uv run pycourse send` lähettää käsin, ja
   `check --offline` (tai `PYCOURSE_OFFLINE=1`) vain tallentaa.

Sivuston osoite tulee `kit.toml`-tiedoston kentästä `api_origin`; `PYCOURSE_API_ORIGIN`-muuttuja
korvaa sen, jos se on asetettu (myös tyhjänä). Niin kauan kuin osoite on tyhjä, tulokset vain
jäävät jonoon: `link` päättyy koodiin 5, kun olet liittänyt oikean muotoisen avaimen, ja `send`
päättyy koodiin 5 yhdistetyllä laitteella (yhdistämättömällä laitteella tulee ensin koodi 6).

Jos välityspalvelin hylkää pienen pyynnön liian suurena (413), lähetys keskeytyy ja tulokset
jäävät jonoon. Työkalupakki merkitsee vain yhden tuloksen: sen, joka hylättiin yksin
lähetettynä; kun myöhemmässä lähetyksessä yksin hylätään toinen tulos tai merkitty menee läpi,
vanha merkintä poistuu. Merkinnät pidetään tili- ja sivustokohtaisesti, joten yhden tilin
lähetys ei poista toisen tilin merkintää. Seuraava `send` yrittää merkittyä tulosta viimeisenä,
muiden jälkeen. Jos se hylätään joka kerta, `uv run pycourse send --skip-refused` poistaa jonosta
lähettämättä vain sen tuloksen ja lähettää loput. Se poistaa vain sen tilin ja sivuston merkityn
tuloksen, joihin laite on juuri nyt yhdistetty. Jos laite yhdistettiin uudelleen sillä aikaa, kun
komento odotti toista lähetystä, se pysähtyy koodiin 5 ja kertoo siitä; mitään ei poisteta eikä
lähetetä. Sama tapahtuu, jos toinen lähetys siirsi hylkäysmerkinnän odotuksen aikana: mitään ei
ohiteta, ja komento päättyy yhteyden muutoksen koodiin (5) - aja se uudelleen. Poistettua tulosta ei lähetetä uudelleen. Jos aiempi yritys ehti sivustolle ennen kuin
sen vastaus katosi, tulos voi jo olla siellä. Tällä tietokoneella `status` näyttää sen muodossa
"ei lähetetty, ohitit sen itse" (`skipped` tulosteessa `status --json`), ei palvelimen
hylkäämänä. Jotta harjoitus varmasti kirjautuu sivustolle, aja sen `check` uudelleen.

Vain yksi komento lähettää kerrallaan: jos `send` tai `check`- tai `link`-komennon jälkeinen
lähetys alkaa, kun toinen komento lähettää, se kertoo siitä, odottaa toisen loppua ja lähettää
sitten sen, mitä jonossa vielä on. `link` (kun se tallentaa uuden yhdistämisen) ja `unlink`
odottavat käynnissä olevaa lähetystä samalla tavalla: se viedään loppuun sillä avaimella, jolla
se alkoi, eikä `unlink`-komennon jälkeen lähetetä mitään.

Missä avain on: asetuskansiossa, ei koskaan työkalupakin kansiossa. Kansio on `PYCOURSE_HOME`, jos
se on asetettu eikä ole tyhjä (polun pitää olla absoluuttinen: suhteellinen antaa koodin 4 ja
selityksen; huomaa, että lainausmerkkien sisällä `~` ei laajennu, joten kirjoita
`PYCOURSE_HOME="$HOME/kansio"` eikä `PYCOURSE_HOME="~/kansio"`), muuten `$XDG_CONFIG_HOME/python-course/`, jos `XDG_CONFIG_HOME` on absoluuttinen polku, muuten
`~/.config/python-course/` (tyhjää tai suhteellista `XDG_CONFIG_HOME`-arvoa ei huomioida).
Samassa kansiossa on myös `state.json` paikallisine tuloksineen. `uv run pycourse doctor` näyttää
tämän kansion ja työkalupakin tiedostot siinä.

Työkalupakki pitää kansion yksityisenä. Jos muut käyttäjät voivat lukea tai avata oletuskansiota
tai `XDG_CONFIG_HOME`-kansiota (esimerkiksi varmuuskopiosta palauttamisen jälkeen), työkalupakki
asettaa sen oikeuksiksi 0700 ja tulostaa varoituksen. `PYCOURSE_HOME`-muuttujalla asettamassasi
kansiossa voi olla muiden ohjelmien tietoja, joten työkalupakki ei koskaan muuta sen oikeuksia:
jos muut käyttäjät voivat lukea tai avata sen, työkalupakki kieltäytyy toimimasta (koodi 3) ja
kertoo, miten sen voi korjata: `chmod 700` kansiolle, jos se on vain työkalupakkia varten, tai
toinen kansio `PYCOURSE_HOME`-muuttujaan. Jos muut käyttäjät voivat lukea avaintiedostoa,
`check`, `link` ja `send` asettavat sen oikeuksiksi 0600 ja tulostavat varoituksen; muut komennot
eivät lue avainta eivätkä muuta sen oikeuksia. Jos korjaus ei onnistu tai kansiota ei voi avata
lainkaan, työkalupakki kieltäytyy toimimasta (koodi 3) eikä käytä avainta. Kansio, johon muut
käyttäjät voivat kirjoittaa, hylätään aina (koodi 3). Kansion polku, jota ei voi käyttää (se
kulkee esimerkiksi tiedoston kautta), antaa koodin 4 ja viestin, jossa mainitaan polku ja se,
mistä se tulee (`PYCOURSE_HOME`, `XDG_CONFIG_HOME` tai oletuskansio `~/.config/python-course`),
jotta tiedät, mikä asetus pitää korjata. Ohje
(`--help`) ei tarkista kansiota, vaikka `PYCOURSE_HOME` olisi suhteellinen.

Jos haluat poistaa työkalupakin tiedot tältä tietokoneelta, poista vain työkalupakin tiedostot:
`state.json`, `state.lock`, `send.lock`, `device-key`, varmuuskopiot `state.json.bak-...` sekä
jäljelle jääneet väliaikaistiedostot `.state.<16 heksadesimaalinumeroa>.tmp` ja
`.device-key.<8 merkkiä>.tmp`. `doctor` listaa vain tavalliset tiedostot, joilla on täsmälleen
nämä nimet. Oletuskansiossa
`~/.config/python-course/` on vain niitä, joten sen voi poistaa kokonaan; `PYCOURSE_HOME`- tai
`XDG_CONFIG_HOME`-muuttujalla asetetussa kansiossa voi olla muiden ohjelmien tiedostoja, joten
älä poista itse kansiota.

Älä koskaan commitoi avainta. Jos työkalupakin kansio on git-repositorio, työkalupakki kieltäytyy
suorittamasta komentoja `check`, `link` ja `send` (koodi 3), kun git seuraa avaintiedostoa tai kun
avain löytyy tiedoston nimestä, seuratusta tekstitiedostosta tai seuraamattomasta
tekstitiedostosta, jota git ei ohita. Gitin ohittamia tiedostoja (myös ratkaisujasi kansiossa
`work/`) ja binääritiedostoja ei tarkisteta, joten älä liitä avainta niihinkään. Jos gitiä ei ole
asennettu, tämä tarkistus ohitetaan. Jos git löytyy mutta ei toimi (esimerkiksi macOSin tynkä,
joka vain tarjoaa kehitystyökalujen asennusta), `check`, `link` ja `send` pysähtyvät sen sijaan
koodiin 4, kun taas `doctor` vain varoittaa. Voit perua
avaimen profiilissa milloin tahansa; `uv run pycourse unlink` poistaa sen tältä tietokoneelta ja
säilyttää paikalliset tulokset.

Jos työkalupakki kertoo, että `state.json` on vioittunut tai tehty uudemmalla versiolla, suorita
`uv run pycourse repair-state`: se tallentaa varmuuskopion tiedoston viereen ja luo uuden
tilatiedoston.

## Vihjeet

Jokaisella bossilla ja monella harjoituksella on kirjoitetut vihjeet:

```sh
uv run pycourse hint HARJOITUKSEN_ID
```

Jokainen kutsu antaa seuraavan vihjeen (viimeisen jälkeen se toistuu). Kun olet kerran ottanut
vihjeen, se merkitään kaikkiin saman harjoituksen myöhempiin hyväksyttyihin tarkistuksiin.
Työkalupakin harjoitukset antavat yhtä paljon pisteitä vihjeiden kanssa ja ilman. Tutorin vihje
(`/hint`, joka ajaa `hint --mark-only`) merkitään samoin, mutta se ei kuluta kirjoitettua vihjettä:
seuraava `hint`-kutsu näyttää silti seuraavan vihjeen, jota et ole vielä nähnyt. Vihjeet
kirjoitetaan ensin venäjäksi; jos kielelläsi ei ole vielä vihjeitä, saat venäjänkielisen tekstin.
Koko kurssin voi tehdä pelkillä näillä vihjeillä.

## Tutor Claude Codessa (valinnainen)

Avaa työkalupakin kansio Claude Codessa ja käytä komentoja:

- `/hint HARJOITUKSEN_ID` - vihje, joka auttaa katsomaan tehtävää uudesta näkökulmasta, ilman
  ratkaisua;
- `/boss-review HARJOITUKSEN_ID` - jo läpäistyn bossin katselmointi;
- `/practice` - pieniä harjoitustehtäviä heikoimmista aiheista.

Yksityisyys: tutor lähettää koodisi, työkalupakin tiedostot ja keskustelun Claude Coden
mallintarjoajalle. Kurssisivusto ja työkalupakki eivät itse lähetä mitään mallille. Ennen
ensimmäistä käyttöä jokainen komento suorittaa `uv run pycourse tutor-consent` ja näyttää
ilmoituksen; hyväksy suorittamalla itse omassa päätteessäsi
`uv run pycourse tutor-consent --accept`. Peru suostumus komennolla
`uv run pycourse tutor-consent --revoke`. Suostumus annetaan tilikohtaisesti: ennen `link`-komentoa
annettu suostumus kuuluu yhdistämättömälle laitteelle, joten `link`-komennon jälkeen tutor kysyy
uudelleen (koodi 7), kunnes ajat `tutor-consent --accept` yhdistetylle tilille. Suostumusta
kysytään kerran kutakin tiliä kohden tällä tietokoneella: tili, joka ei ole vielä suostunut täällä,
ja `unlink` saavat sen kysymään uudelleen, mutta uusi yhdistäminen tiliin, joka on jo suostunut
täällä, käyttää sen aiempaa suostumusta. Suostumus tarkistetaan tutorin komennon sisällä, joten
itse komento ja sen perään kirjoittamasi teksti (esimerkiksi `/hint`-komennon jälkeen) päätyvät
mallille Claude Coden kautta jo ennen tarkistusta; suostumus koskee sitä, mitä tutor lukee sen
jälkeen, kuten harjoitustiedostojasi.

Vain `/practice` saa tietää edistymisestäsi, ja vain komennolla `uv run pycourse status --tutor`;
`/hint` ja `/boss-review` eivät suorita `status`-komentoa (`/boss-review` pyytää sinua ajamaan
`check`-komennon itse ja kertomaan vain, menikö tarkistus läpi (paluukoodi 0) vai ei). Kun
suostumus on annettu, `tutor-consent` tulostaa lisäksi `link:`-rivin: läpinäkymättömän
yhteysmerkin, joka vaihtuu jokaisella `link`- ja `unlink`-komennolla (`none`, jos laitetta ei ole
yhdistetty), eikä se kerro tiliä. Tutorkomennot panevat sen muistiin, ja jokaisen tauon jälkeen,
jossa ne odottavat vastaustasi, ne ajavat `tutor-consent`-komennon uudelleen ja pysähtyvät, jos
suostumusta ei ole tai merkki on muuttunut. Näin peruttu suostumus, uudelleenyhdistäminen tai
tilin vaihto tauon aikana ei anna niiden lukea tiedostoja eikä merkitä vihjettä.
`hint ID --mark-only` itse päättyy koodiin 7, jos yhdistetyllä tilillä ei ole suostumusta.
Tiedostoistasi tutorkomennot saavat lukea vain harjoituksen työkansion `.py`-tiedostot,
`pyproject.toml`-tiedoston suoraan siitä kansiosta, jos sellainen on, ja harjoituksen testien
`.py`-tiedostot; muita kuin `.py`-tiedostoja ne eivät saa lukea. Kurssimateriaaleista ne saavat
lukea lisäksi tehtävän tekstin (tiedosto, jonka `readme`-kenttä kertoo komennon
`uv run pycourse where ID --json` tulosteessa) ja tiedoston `course/index.json`. Tutorin näkymä
tulostaa JSONin, jossa on tasan työkalupakin kieli (`locale`), läpäistyjen harjoitusten
tunnisteet (`passed`) ja kunkin
harjoituksen käytettyjen vihjeiden määrä (`hintsUsed`): ei käyttäjänimeä, GitHub-tunnistetta,
aikoja, lähetyksen tilaa eikä muiden tilien tietoja. Se tarkistaa suostumuksen samoista
tiedoista; ilman suostumusta stdout jää tyhjäksi, stderriin tulee lyhyt varoitus ja
paluukoodi on 7. `tutor-consent`, `status --tutor` ja `hint ID --mark-only` eivät koskaan tulosta asetuskansion polkua
eivätkä virheen jäljitystä (traceback), eivät edes varoituksissa ja virheissä eivätkä edes
`PYCOURSE_DEBUG=1`-asetuksella: ne puhuvat vain "työkalupakin asetuskansiosta" ja ohjaavat komentoon
`uv run pycourse status`, jonka ajat itse nähdäksesi tiedot.

Työkalupakin Claude Code -asetukset (`.claude/settings.json`) kieltävät Claude Codea suorittamasta
komentoja `link`, `unlink`, `repair-state` ja `tutor-consent --accept` (myös yleisiä muunnelmia,
kuten `--lang ru` ennen komentoa) sekä lukemasta tai muokkaamasta oletusasetuskansiota
`~/.config/python-course/`, `.env*`-tiedostoja ja `device-key*`-tiedostoja. Komennosta `status`
ne sallivat vain muodon `status --tutor`. Säännöt ovat
varotoimi, eivät takuu: omat Claude Code -asetuksesi voivat sallia enemmän, ja suostumus on
tarkoitus antaa itse omassa päätteessäsi. Lisäksi tutorin
komennot ohjeistavat mallia olemaan koskaan lukematta asetuskansiota (missä se sitten onkin) ja
olemaan suorittamatta komentoja `send` ja `check`. Jos olet siirtänyt asetuskansion
`PYCOURSE_HOME`- tai `XDG_CONFIG_HOME`-muuttujalla, sitä suojaavat vain nämä ohjeet, eivät
asetukset.

## Uusi versio

Kun otat uuden version käyttöön, kloonaa työkalupakki uuteen kansioon ja kopioi `work/`-kansiosi
sinne. Asetuskansio on työkalupakin ulkopuolella, joten yhdistäminen ja paikalliset tulokset
säilyvät.

Tavallinen `pytest`-ajo työkalupakin kansiosta ei katso kansioihin `course/` ja `work/`:
harjoitusten testit ajetaan harjoitus kerrallaan komennolla `uv run pycourse check`.

## Komennot

| Komento                              | Mitä se tekee                                                       |
| ------------------------------------ | ------------------------------------------------------------------- |
| `start ID [--scaffold]`              | Kopioi puuttuvat aloitustiedostot (tai pohjan) kansioon `work/`.    |
| `check ID [--offline]`               | Tarkistaa ratkaisun, tallentaa läpäisyn, lähettää jos yhdistetty.   |
| `status [--json\|--tutor]`           | Tulokset, jono ja yhdistämisen tila / tutorin näkymä. Ei verkkoa.   |
| `where ID [--json]`                  | Tehtävänannon ja työkansion polut.                                  |
| `hint ID [--mark-only]`              | Seuraava kirjoitettu vihje / vain tutorin vihjeen merkintä.         |
| `link` / `unlink`                    | Yhdistä laite avaimella / poista avain.                             |
| `send [--skip-refused]`              | Lähetä jono / poista ensin yksin hylätty tulos (413).               |
| `lang KIELI`                         | Tallenna kieli: `ru`, `en` tai `fi`.                                |
| `tutor-consent [--accept\|--revoke]` | Näytä tutorin yksityisyysilmoitus / anna tai peru suostumus.        |
| `repair-state`                       | Varmuuskopioi vioittunut `state.json` ja aloita uusi.               |
| `doctor`                             | Tarkista Python, kurssin tiedostot ja importit; näytä asetuskansio. |

Hakasulkeissa ovat valinnaiset osat. Suorita jokainen muodossa `uv run pycourse KOMENTO`. Ohje
(`--help`, myös komennon jälkeen) ei lue tallennettua kieltä, joten pyydä se omalla kielelläsi
`--lang`-valitsimella:

```sh
uv run pycourse --lang fi --help
```

## Paluukoodit

| Koodi | Merkitys                                                                                                                          |
| ----- | --------------------------------------------------------------------------------------------------------------------------------- |
| 0     | Onnistui.                                                                                                                         |
| 1     | Tarkistus ei mennyt läpi. Katso rivi `reason:`.                                                                                   |
| 2     | Tuntematon komento, valitsin tai harjoituksen tunniste, tai väärän muotoinen avain.                                               |
| 3     | Turvallisuussyistä keskeytetty: git seuraa avainta, avain tai asetuskansio on työkalupakissa, tai niitä ei saatu yksityisiksi.    |
| 4     | Ympäristö: väärä Python, huono asetuspolku, vioittunut `state.json` tai indeksitiedosto, virheellinen palvelimen vastaus.         |
| 5     | Palvelin ei ole saatavilla tai määritetty, tai laite yhdistettiin uudelleen tai hylkäysmerkintä siirtyi `send --skip-refused`-odotuksessa. Tulokset säilyvät. |
| 6     | Laitetta ei ole yhdistetty tai avain hylättiin: yhdistä uudelleen.                                                                |
| 7     | Tutor tarvitsee suostumuksesi (`tutor-consent`).                                                                                  |
| 130   | Komento keskeytettiin Ctrl+C:llä.                                                                                                 |
