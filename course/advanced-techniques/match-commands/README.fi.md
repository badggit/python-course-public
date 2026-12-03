# Komennot match-lauseella

Tämä jatkaa `match`-oppitunnin minieditoria: sama funktio `describe`, mutta komentoja on enemmän,
ja paketin testit tarkistavat hahmojen järjestyksen.

## Tehtävä

Kirjoita tiedostoon `solution.py` funktio `describe(command: list[str]) -> str`. Komento on
sanalista, kuten kutsun `split()` jälkeen. Valitse vastaus `match`-lauseella:

- `[]` - `"empty command"`;
- `["status"]` - `"show status"`;
- `["restart", SERVICE]` - `"restart SERVICE"`;
- tasan kolme sanaa `["deploy", SERVICE, "--force"]` - `"force deploy SERVICE"`;
- mikä tahansa muu komento `deploy`, jossa on ainakin `SERVICE` - `"deploy SERVICE"`: `["deploy", SERVICE]`
  ja `deploy` millä tahansa sanoilla `SERVICE`-sanan jälkeen, paitsi tasan yhdellä `--force`-sanalla. Esimerkiksi
  `["deploy", "api", "--force", "--dry-run"]` on `"deploy api"`;
- mikä tahansa muu ei-tyhjä lista - `"unknown command: NAME"`, jossa `NAME` on ensimmäinen sana.
  Tähän kuuluvat myös tunnetut sanat väärällä argumenttien määrällä, esimerkiksi
  `["status", "api"]` tai `["restart"]`.

`case`-haarojen järjestyksellä on väliä: yleinen hahmo tarkemman yläpuolella peittää sen.

Funktio ei muuta saamaansa listaa.

```python
describe(["restart", "api"])
# 'restart api'
describe(["deploy", "api", "--force"])
# 'force deploy api'
describe(["deploy", "api", "--dry-run"])
# 'deploy api'
describe(["rollback", "api"])
# 'unknown command: rollback'
```

## Miten tarkistat

```sh
uv run pycourse start match-commands
uv run pycourse check match-commands
uv run pycourse hint match-commands
```

`start` luo tiedoston `work/match-commands/solution.py`, jossa on tynkä.
