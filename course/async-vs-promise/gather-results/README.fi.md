# Sanojen pituudet gatherilla

Tämä jatkaa minieditoria oppitunnilta, joka käsittelee funktioita `asyncio.run` ja `gather`: samat sanojen pituudet, mutta
nyt paketin testit tarkistavat sanojen pituudet.

## Tehtävä

Tiedostossa `solution.py` on jo korutiini `word_length(word: str) -> int`. Se palauttaa sanan
pituuden ja antaa sitä ennen vuoron tapahtumasilmukalle yhtä monta kertaa kuin sanassa on kirjaimia, joten lyhyet
sanat ovat valmiita ennen pitkiä. Älä muuta sitä.

Kirjoita `async def gather_lengths(words: list[str]) -> list[int]`:

- se kutsuu jokaiselle listan `words` sanalle tämän moduulin funktiota `word_length` ja suorittaa kaikki kutsut yhdessä
  funktiolla `asyncio.gather` eikä yksi kerrallaan;
- se palauttaa listan lukuja eikä korutiineja: `gather`-kutsun tulosta pitää odottaa `await`-lausekkeella;
- tuloksen järjestys on listan `words` järjestys eikä valmistumisjärjestys;
- tyhjälle listalle se palauttaa `[]`.

Testit korvaavat funktion `word_length` omalla versiollaan, joka kirjaa jokaisen kutsun alun ja lopun,
joten kutsu nimenomaan funktiota `word_length` nimeltä äläkä sen koodin kopiota.

```python
asyncio.run(gather_lengths(["billing", "api", "auth"]))
# [7, 3, 4]
asyncio.run(gather_lengths([]))
# []
```

## Miten tarkistat

```sh
uv run pycourse start gather-results
uv run pycourse check gather-results
uv run pycourse hint gather-results
```

`start` luo tiedoston `work/gather-results/solution.py`, jossa on valmis `word_length` ja tynkä
`gather_lengths`.
