# Käynnistyskohdat tiedostosta pyproject.toml

Tämä jatkaa `pyproject.toml`-oppitunnin minieditoria: siellä luit listan `tools`, ja tässä luet
samalla tekniikalla projektin komennot.

## Tehtävä

Kirjoita tiedostoon `solution.py` funktio `read_entry_points(pyproject_text: str) -> dict[str, str]`.
Se saa tiedoston `pyproject.toml` tekstin, jäsentää sen moduulilla `tomllib` ja palauttaa taulukon
`[project.scripts]` sanakirjana: avain on komennon nimi, arvo merkkijono `"module:function"`,
tiedoston järjestyksessä.

```python
text = """
[project]
name = "devkit"

[project.scripts]
devkit = "devkit.cli:main"
devkit-server = "devkit.server:main"
"""

read_entry_points(text)
# {'devkit': 'devkit.cli:main', 'devkit-server': 'devkit.server:main'}
read_entry_points('[project]\nname = "devkit"\n')
# {}
```

- Projekti ilman komentoja on tavallinen tapaus: jos taulukkoa `[project.scripts]` tai edes
  taulukkoa `[project]` ei ole, funktio palauttaa tyhjän sanakirjan `{}`.
- Taulukon voi kirjoittaa myös rivinä `scripts = { devkit = "devkit.cli:main" }` taulukon
  `[project]` sisällä: `tomllib`-moduulille se on sama taulukko.
- Rikkinäinen TOML ei ole projekti ilman komentoja: älä sieppaa virhettä
  `tomllib.TOMLDecodeError`.

## Miten tarkistat

```sh
uv run pycourse start read-entry-points
uv run pycourse check read-entry-points
uv run pycourse hint read-entry-points
```

`start` luo tiedoston `work/read-entry-points/solution.py`, jossa on tynkä. Testien esimerkkitiedosto
on harjoituksen tiedostossa `tests/data/pyproject.toml`: siinä on myös `[tool.devkit.server]`, jota
funktio ei lue.
