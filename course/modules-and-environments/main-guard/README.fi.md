# Lohko `__main__`

Tämä jatkaa oppitunnin `python -m` minieditoria: sama `greeting`, mutta nyt moduuli
ajetaan oikealla komennolla, ja testit tarkistavat, ettei moduulin tuonti tulosta mitään.

## Tehtävä

Kirjoita tiedostoon `greet.py`:

- funktio `greeting(name: str) -> str`, joka palauttaa tervehdyksen `Hello, NAME!`;
- ajo komennolla `python -m greet NAME` harjoituksen kansiosta: se tulostaa `greeting(NAME)` yhdelle
  riville ja päättyy koodilla 0.

```python
greeting("api")
# 'Hello, api!'
```

```sh
uv run pycourse start main-guard
cd work/main-guard
# write greet.py, then run it
uv run python -m greet api
```

```text
Hello, api!
```

Moduulin tuonti, esimerkiksi `import greet` testissä tai kollegan koodissa, ei saa tulostaa mitään. Komento
suoritetaan suorassa ajossa: sekä `python -m greet api` että `python greet.py api`.

## Miten tarkistat

```sh
uv run pycourse start main-guard
uv run pycourse check main-guard
uv run pycourse hint main-guard
```

`start` luo tiedoston `work/main-guard/greet.py`, jossa on tynkä. Testit lataavat tiedoston `greet.py` ja ajavat
komennot `python -m greet` ja `python greet.py` erillisenä prosessina kansiosta `work/main-guard/`.
