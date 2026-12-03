# Loki stderr-virtaan

Tämä jatkaa oppituntia "stdout on protokollan kanava": MCP-palvelimen stdout-virtaa lukee asiakas,
joten virheenjäljitys ja lokit kirjoitetaan stderr-virtaan.

## Tehtävä

Kirjoita tiedostoon `solution.py` funktio `report(message: str) -> None`. Se kirjoittaa
`message`-arvon stderr-virtaan yhtenä rivinä: tekstin ja lopussa rivinvaihdon `\n`. stdout-virtaan
funktio ei kirjoita mitään eikä palauta mitään (`None`).

- `message` on yhden rivin teksti: siinä ei ole rivinvaihtoja, mutta se voi olla tyhjä.
- Jokainen kutsu tuottaa täsmälleen yhden rivin, vaikka `message` olisi tyhjä.
- Viesti kirjoitetaan sellaisenaan, ilman etuliitteitä ja aikaa.

```python
report("api slow")
report("auth down")
# stderr:
# api slow
# auth down
# stdout: пусто
```

## Miten tarkistat

```sh
uv run pycourse start stderr-logging
uv run pycourse check stderr-logging
uv run pycourse hint stderr-logging
```

`start` luo tiedoston `work/stderr-logging/solution.py` tyngällä.
