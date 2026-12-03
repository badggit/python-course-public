from typing import Literal

Locale = Literal["ru", "en", "fi"]
LOCALES: tuple[Locale, ...] = ("ru", "en", "fi")


def as_locale(value: str | None) -> Locale | None:
    for locale in LOCALES:
        if value == locale:
            return locale
    return None


# Every line the CLI prints to the learner. Machine-readable lines such as
# `reason: tests-failed` are printed as is and are not part of this catalog.
MESSAGES: dict[str, dict[Locale, str]] = {
    # Check results.
    "check.passed": {
        "ru": "Проверка {exercise} пройдена.",
        "en": "Check {exercise} passed.",
        "fi": "Tehtävän {exercise} tarkistus meni läpi.",
    },
    "check.failed": {
        "ru": "Проверка {exercise} не пройдена.",
        "en": "Check {exercise} failed.",
        "fi": "Tehtävän {exercise} tarkistus ei mennyt läpi.",
    },
    "check.saved": {
        "ru": "Результат сохранён на этом компьютере.",
        "en": "The result is saved on this computer.",
        "fi": "Tulos on tallennettu tälle koneelle.",
    },
    "check.repeat-today": {
        "ru": (
            "Упражнение {exercise} уже засчитано сегодня, "
            "этот повтор остаётся только здесь и не отправляется."
        ),
        "en": (
            "{exercise} is already counted for today, "
            "so this repeat stays local and is not sent."
        ),
        "fi": (
            "{exercise} on jo laskettu tälle päivälle, "
            "joten tämä toisto jää vain tälle koneelle eikä sitä lähetetä."
        ),
    },
    "check.output-tail": {
        "ru": "Последние строки вывода:",
        "en": "Last lines of the output:",
        "fi": "Tulosteen viimeiset rivit:",
    },
    "check.next-hint": {
        "ru": "Застряли? Возьмите подсказку: uv run pycourse hint {exercise}",
        "en": "Stuck? Get a hint: uv run pycourse hint {exercise}",
        "fi": "Jumissa? Pyydä vihje: uv run pycourse hint {exercise}",
    },
    "check.stale-run": {
        "ru": (
            "Пока шла проверка, файл состояния был восстановлен. "
            "Результат не записан, запустите проверку ещё раз."
        ),
        "en": (
            "The state file was repaired while this check was running. "
            "The result was not saved; run the check again."
        ),
        "fi": (
            "Tilatiedosto korjattiin tarkistuksen aikana. "
            "Tulosta ei tallennettu, joten aja tarkistus uudelleen."
        ),
    },
    "check.invalid-event": {
        "ru": (
            "Набор собрал событие, которое сервер не примет. "
            "Это ошибка набора, сообщите о ней, пожалуйста."
        ),
        "en": (
            "The kit built an event the server would not accept. "
            "This is a bug in the kit; please report it."
        ),
        "fi": (
            "Paketti loi tapahtuman, jota palvelin ei hyväksyisi. "
            "Tämä on paketin virhe, ilmoitathan siitä."
        ),
    },
    # Explanations for every CheckReason and McpReason except "passed".
    "reason.tests-failed": {
        "ru": "Не все тесты прошли. Посмотрите, какой тест упал и что он ожидал.",
        "en": "Some tests failed. See which test failed and what it expected.",
        "fi": (
            "Osa testeistä ei mennyt läpi. Katso, mikä testi kaatui ja mitä se odotti."
        ),
    },
    "reason.work-missing": {
        "ru": (
            "Рабочей папки {path} нет. "
            "Создайте её командой: uv run pycourse start {exercise}"
        ),
        "en": (
            "The work folder {path} does not exist. "
            "Create it with: uv run pycourse start {exercise}"
        ),
        "fi": (
            "Työkansiota {path} ei ole. Luo se komennolla: uv run pycourse start "
            "{exercise}"
        ),
    },
    "reason.timeout": {
        "ru": (
            "Тесты выполнялись слишком долго и были остановлены. "
            "Поищите бесконечный цикл или код, который ждёт ввода."
        ),
        "en": (
            "The tests ran too long and were stopped. "
            "Look for an endless loop or code that waits for input."
        ),
        "fi": (
            "Testit kestivät liian kauan, joten ne pysäytettiin. "
            "Etsi päättymätöntä silmukkaa tai koodia, joka odottaa syötettä."
        ),
    },
    "reason.runner-error": {
        "ru": "pytest не смог запустить тесты. Подробности - в выводе выше.",
        "en": "pytest could not run the tests. See the output above for details.",
        "fi": (
            "pytest ei pystynyt ajamaan testejä. Katso tiedot yllä olevasta "
            "tulosteesta."
        ),
    },
    "reason.server-did-not-start": {
        "ru": (
            "Ваш MCP-сервер не запустился или не ответил вовремя. "
            "Запустите его вручную и посмотрите на ошибки."
        ),
        "en": (
            "Your MCP server did not start or did not answer in time. "
            "Start it by hand and look at the errors."
        ),
        "fi": (
            "MCP-palvelimesi ei käynnistynyt tai ei vastannut ajoissa. "
            "Käynnistä se itse ja katso virheilmoitukset."
        ),
    },
    "reason.tool-not-found": {
        "ru": (
            "Сервер запустился, но инструмента {tool} в нём нет. "
            "Проверьте имя инструмента и то, как он зарегистрирован."
        ),
        "en": (
            "The server started, but it has no tool named {tool}. "
            "Check the tool name and how it is registered."
        ),
        "fi": (
            "Palvelin käynnistyi, mutta siinä ei ole työkalua nimeltä {tool}. "
            "Tarkista työkalun nimi ja se, miten se on rekisteröity."
        ),
    },
    "reason.unexpected-result": {
        "ru": (
            "В случае {case} инструмент вернул не то, что ожидалось. "
            "Сравните ответ с контрактом в условии."
        ),
        "en": (
            "In case {case} the tool returned an unexpected result. "
            "Compare the answer with the contract in the task."
        ),
        "fi": (
            "Tapauksessa {case} työkalu palautti odottamattoman tuloksen. "
            "Vertaa vastausta tehtävänannon sopimukseen."
        ),
    },
    # Sending.
    "send.result": {
        "ru": "Отправлено событий: {sent}. Осталось в очереди: {kept}.",
        "en": "Events sent: {sent}. Still in the queue: {kept}.",
        "fi": "Lähetettyjä tapahtumia: {sent}. Jonossa edelleen: {kept}.",
    },
    "send.nothing": {
        "ru": "Очередь пуста, отправлять нечего.",
        "en": "The queue is empty, there is nothing to send.",
        "fi": "Jono on tyhjä, lähetettävää ei ole.",
    },
    "send.rejected": {
        "ru": (
            "Сервер не принял событий: {count}. Они останутся только на этом "
            "компьютере."
        ),
        "en": (
            "Events the server did not accept: {count}. They stay on this computer "
            "only."
        ),
        "fi": (
            "Palvelin ei hyväksynyt tapahtumia: {count}. Ne jäävät vain tälle koneelle."
        ),
    },
    "send.unknown-exercise": {
        "ru": (
            "Событий для упражнений, которых нет на сервере: {count}. "
            "Возможно, версии набора и сайта разошлись."
        ),
        "en": (
            "Events for exercises the server does not know: {count}. "
            "The kit and the site may be out of sync."
        ),
        "fi": (
            "Tapahtumia tehtävistä, joita palvelin ei tunne: {count}. "
            "Paketin ja sivuston versiot voivat erota toisistaan."
        ),
    },
    "send.retry-after": {
        "ru": "Повторите через {seconds} с: uv run pycourse send",
        "en": "Try again in {seconds} s: uv run pycourse send",
        "fi": "Yritä uudelleen {seconds} sekunnin kuluttua: uv run pycourse send",
    },
    "send.stop.invalid-key": {
        "ru": (
            "Сервер не принял ключ устройства, возможно, он отозван. "
            "Создайте новый ключ в профиле и выполните: uv run pycourse link"
        ),
        "en": (
            "The server did not accept the device key; it may have been revoked. "
            "Create a new key in your profile and run: uv run pycourse link"
        ),
        "fi": (
            "Palvelin ei hyväksynyt laiteavainta, se on ehkä peruttu. "
            "Luo profiilissasi uusi avain ja aja: uv run pycourse link"
        ),
    },
    "send.stop.rate-limited": {
        "ru": (
            "Сервер просит подождать: слишком много запросов. События остаются в "
            "очереди."
        ),
        "en": (
            "The server asks you to wait: too many requests. Events stay in the queue."
        ),
        "fi": (
            "Palvelin pyytää odottamaan, koska pyyntöjä on liikaa. Tapahtumat jäävät "
            "jonoon."
        ),
    },
    "send.stop.unavailable": {
        "ru": (
            "Сервер сейчас недоступен. События сохранены "
            "и уйдут при следующей отправке: uv run pycourse send"
        ),
        "en": (
            "The server cannot be reached right now. Events are saved "
            "and will go out with the next send: uv run pycourse send"
        ),
        "fi": (
            "Palvelimeen ei saada nyt yhteyttä. Tapahtumat on tallennettu "
            "ja ne lähtevät seuraavalla lähetyksellä: uv run pycourse send"
        ),
    },
    "send.stop.protocol-error": {
        "ru": (
            "Сервер ответил не так, как ожидает набор. "
            "События остаются в очереди. Возможно, набор пора обновить."
        ),
        "en": (
            "The server answered in a way the kit does not expect. "
            "Events stay in the queue. The kit may need an update."
        ),
        "fi": (
            "Palvelin vastasi tavalla, jota paketti ei odota. "
            "Tapahtumat jäävät jonoon. Paketti saattaa tarvita päivityksen."
        ),
    },
    "send.too-large-kept": {
        "ru": (
            "Прокси или сервер отклонили небольшие запросы как слишком большие (413). "
            "Отправка остановлена, событий осталось в очереди: {count}. Следующая "
            "отправка попробует отклонённое событие последним, после остальных: "
            "uv run pycourse send. Если его отклоняют каждый раз, уберите его из "
            "очереди: uv run pycourse send --skip-refused"
        ),
        "en": (
            "A proxy or the server refused small requests as too large (413). Sending "
            "stopped. Events kept in the queue: {count}. The next send tries the "
            "refused event last, after the others: uv run pycourse send. If it is "
            "refused every time, drop it from the queue: "
            "uv run pycourse send --skip-refused"
        ),
        "fi": (
            "Välityspalvelin tai palvelin hylkäsi pienet pyynnöt liian suurina (413). "
            "Lähetys keskeytettiin. Jonoon jääneitä tapahtumia: {count}. Seuraava "
            "lähetys yrittää hylättyä tapahtumaa viimeisenä, muiden jälkeen: "
            "uv run pycourse send. Jos se hylätään joka kerta, poista se jonosta: "
            "uv run pycourse send --skip-refused"
        ),
    },
    "send.skipped": {
        "ru": (
            "Событий, которые в последней отправке отклонил ответ 413, хотя их "
            "отправляли по одному, убрано из очереди без отправки: {count}. Набор "
            "больше не будет пытаться их отправить. Если раньше ответ сайта "
            "потерялся, результат мог уже сохраниться на сайте; чтобы засчитать "
            "такое упражнение наверняка, запустите его проверку ещё раз."
        ),
        "en": (
            "Events refused with 413 when sent alone in the latest send, dropped "
            "from the queue without sending: {count}. The kit will not try to send "
            "them again. If an earlier answer from the site was lost, the result may "
            "already be stored there; to record such an exercise for sure, run its "
            "check again."
        ),
        "fi": (
            "Viimeisimmässä lähetyksessä yksinään lähetettyinä 413-vastauksella "
            "hylättyjä tapahtumia poistettu jonosta lähettämättä: {count}. Paketti "
            "ei yritä lähettää niitä enää. Jos sivuston aiempi vastaus katosi, tulos "
            "voi jo olla tallessa sivustolla; jos haluat tehtävän varmasti "
            "kirjatuksi, aja sen tarkistus uudelleen."
        ),
    },
    "send.waiting": {
        "ru": (
            "Другая команда pycourse сейчас отправляет результаты. Ждём, пока она "
            "закончит."
        ),
        "en": "Another pycourse command is sending results now. Waiting for it to end.",
        "fi": (
            "Toinen pycourse-komento lähettää juuri tuloksia. Odotetaan, että se "
            "päättyy."
        ),
    },
    "send.stop.not-configured": {
        "ru": (
            "Адрес сервера не настроен, поэтому события пока только сохраняются здесь."
        ),
        "en": "No server address is set, so events are only saved here for now.",
        "fi": (
            "Palvelimen osoitetta ei ole asetettu, "
            "joten tapahtumat tallennetaan toistaiseksi vain tänne."
        ),
    },
    "send.stop.not-linked": {
        "ru": (
            "Устройство не привязано к аккаунту. "
            "Создайте ключ в профиле на сайте и выполните: uv run pycourse link"
        ),
        "en": (
            "This device is not linked to an account. "
            "Create a key in your profile on the site and run: uv run pycourse link"
        ),
        "fi": (
            "Tätä laitetta ei ole yhdistetty tiliin. "
            "Luo avain profiilissasi sivustolla ja aja: uv run pycourse link"
        ),
    },
    "send.stop.key-mismatch": {
        "ru": (
            "Файл ключа не совпадает с сохранённой привязкой, поэтому ничего не "
            "отправлено. Привяжите устройство заново: uv run pycourse link"
        ),
        "en": (
            "The key file does not match the saved link, so nothing was sent. "
            "Link the device again: uv run pycourse link"
        ),
        "fi": (
            "Avaintiedosto ei vastaa tallennettua yhdistämistä, joten mitään ei "
            "lähetetty. Yhdistä laite uudelleen: uv run pycourse link"
        ),
    },
    "send.stop.origin-mismatch": {
        "ru": (
            "Устройство привязано к другому адресу сайта курса, чем настроен сейчас, "
            "поэтому ничего не отправлено. Привяжите устройство заново: "
            "uv run pycourse link"
        ),
        "en": (
            "The device was linked to a different course site address than the one "
            "set now, so nothing was sent. Link the device again: uv run pycourse link"
        ),
        "fi": (
            "Laite on yhdistetty eri kurssisivuston osoitteeseen kuin nyt asetettu, "
            "joten mitään ei lähetetty. Yhdistä laite uudelleen: uv run pycourse link"
        ),
    },
    "send.stop.link-changed": {
        "ru": (
            "Пока команда ждала, устройство привязали заново, поэтому ничего не "
            "отброшено и не отправлено. Проверьте привязку (uv run pycourse status) "
            "и при необходимости запустите команду ещё раз."
        ),
        "en": (
            "The device was linked again while this command waited, so nothing was "
            "dropped or sent. Check the link (uv run pycourse status) and run the "
            "command again if needed."
        ),
        "fi": (
            "Laite yhdistettiin uudelleen, kun tämä komento odotti, joten mitään ei "
            "pudotettu eikä lähetetty. Tarkista yhdistäminen (uv run pycourse status) "
            "ja aja komento tarvittaessa uudelleen."
        ),
    },
    "send.stop.mark-moved": {
        "ru": (
            "Пока команда ждала, другая отправка изменила, какое событие отклонено "
            "ответом 413, поэтому ничего не отброшено и не отправлено. Посмотрите "
            "очередь (uv run pycourse status) и при необходимости запустите "
            "uv run pycourse send --skip-refused ещё раз."
        ),
        "en": (
            "Another send changed which event was refused with 413 while this "
            "command waited, so nothing was dropped or sent. Look at the queue "
            "(uv run pycourse status) and run uv run pycourse send --skip-refused "
            "again if needed."
        ),
        "fi": (
            "Toinen lähetys muutti, mikä tapahtuma hylättiin 413-vastauksella, kun "
            "tämä komento odotti, joten mitään ei pudotettu eikä lähetetty. Katso "
            "jono (uv run pycourse status) ja aja uv run pycourse send "
            "--skip-refused tarvittaessa uudelleen."
        ),
    },
    "kit.update-required": {
        "ru": (
            "Вышла новая версия набора. "
            "Скачайте свежую копию и перенесите в неё свою папку work/."
        ),
        "en": (
            "A newer version of the kit is available. "
            "Get a fresh copy and move your work/ folder into it."
        ),
        "fi": (
            "Paketista on uudempi versio. "
            "Hae tuore kopio ja siirrä oma work/-kansiosi siihen."
        ),
    },
    # Exit code 2: usage errors.
    "usage.unknown-exercise": {
        "ru": "Упражнения {exercise} нет. Проверьте id в условии задачи.",
        "en": "There is no exercise {exercise}. Check the id in the task text.",
        "fi": "Tehtävää {exercise} ei ole. Tarkista tunnus tehtävänannosta.",
    },
    "usage.no-scaffold": {
        "ru": (
            "У упражнения {exercise} нет заготовки scaffold/, запустите без --scaffold."
        ),
        "en": "{exercise} has no scaffold/ files; run the command without --scaffold.",
        "fi": (
            "Tehtävällä {exercise} ei ole scaffold/-tiedostoja, "
            "joten aja komento ilman --scaffold-valitsinta."
        ),
    },
    "usage.bad-key-format": {
        "ru": (
            "Это не похоже на ключ устройства. "
            "Скопируйте ключ со страницы профиля целиком, он начинается с pcdk_."
        ),
        "en": (
            "This does not look like a device key. "
            "Copy the whole key from your profile page; it starts with pcdk_."
        ),
        "fi": (
            "Tämä ei näytä laiteavaimelta. "
            "Kopioi koko avain profiilisivultasi, se alkaa merkeillä pcdk_."
        ),
    },
    # Exit code 3: security refusals.
    "security.key-exposed": {
        "ru": (
            "Работа остановлена: ключ устройства найден в файлах, которые видит git. "
            "Места:"
        ),
        "en": "Stopped: the device key was found in files that git can see. Places:",
        "fi": "Pysäytetty: laiteavain löytyi tiedostoista, jotka git näkee. Sijainnit:",
    },
    "security.key-exposed-fix": {
        "ru": (
            "Уберите ключ из этих файлов и из истории git, затем отзовите его "
            "в профиле и привяжите устройство новым ключом."
        ),
        "en": (
            "Remove the key from these files and from the git history, then revoke "
            "it in your profile and link the device with a new key."
        ),
        "fi": (
            "Poista avain näistä tiedostoista ja git-historiasta, peru se sitten "
            "profiilissasi ja yhdistä laite uudella avaimella."
        ),
    },
    "security.home-inside-kit": {
        "ru": (
            "Каталог настроек {path} находится внутри папки набора. Ключ не должен "
            "лежать рядом с кодом: укажите в PYCOURSE_HOME каталог вне набора."
        ),
        "en": (
            "The settings folder {path} is inside the kit folder. The key must not "
            "live next to the code: point PYCOURSE_HOME to a folder outside the kit."
        ),
        "fi": (
            "Asetuskansio {path} on paketin kansion sisällä. Avain ei saa olla "
            "koodin vieressä: aseta PYCOURSE_HOME osoittamaan paketin ulkopuolelle."
        ),
    },
    # Exit code 4: environment and protocol errors.
    "env.python-version": {
        "ru": (
            "Нужен Python 3.15, а запущен {version}. "
            "Запускайте команды через uv run из папки набора."
        ),
        "en": (
            "Python 3.15 is required, but this is {version}. "
            "Run the commands with uv run from the kit folder."
        ),
        "fi": (
            "Tarvitaan Python 3.15, mutta käytössä on {version}. "
            "Aja komennot uv run -komennolla paketin kansiosta."
        ),
    },
    "env.kit-root-missing": {
        "ru": (
            "Папка набора (файл kit.toml) не найдена. Запускайте команды из папки "
            "набора."
        ),
        "en": (
            "The kit folder (the kit.toml file) was not found. Run commands inside it."
        ),
        "fi": (
            "Paketin kansiota (tiedostoa kit.toml) ei löytynyt. Aja komennot sen "
            "sisällä."
        ),
    },
    "env.index-invalid": {
        "ru": (
            "Файл курса {file} повреждён или относится к другой версии набора. "
            "Скачайте свежую копию набора."
        ),
        "en": (
            "The course file {file} is damaged or belongs to another kit version. "
            "Get a fresh copy of the kit."
        ),
        "fi": (
            "Kurssitiedosto {file} on vioittunut tai kuuluu toiseen paketin versioon. "
            "Hae paketista tuore kopio."
        ),
    },
    "env.api-origin": {
        "ru": (
            "Неверный адрес сервера: {origin}. Разрешены только https:// "
            "и http://localhost или http://127.0.0.1 с портом."
        ),
        "en": (
            "Invalid server address: {origin}. Only https:// "
            "and http://localhost or http://127.0.0.1 with a port are allowed."
        ),
        "fi": (
            "Virheellinen palvelimen osoite: {origin}. Sallittuja ovat vain https:// "
            "sekä http://localhost tai http://127.0.0.1 portin kanssa."
        ),
    },
    "env.whoami-invalid": {
        "ru": (
            "Сервер неожиданно ответил при проверке ключа. "
            "Ключ не сохранён, прежняя привязка не изменилась."
        ),
        "en": (
            "The server gave an unexpected answer while checking the key. "
            "The key was not saved and the previous link has not changed."
        ),
        "fi": (
            "Palvelin vastasi odottamattomasti avainta tarkistettaessa. "
            "Avainta ei tallennettu, eikä aiempi yhdistäminen muuttunut."
        ),
    },
    "env.key-check-failed": {
        "ru": (
            "Не удалось проверить, отслеживает ли git ключ устройства. "
            "Убедитесь, что git установлен и работает, и повторите."
        ),
        "en": (
            "Could not check whether git tracks the device key. "
            "Make sure git is installed and works, then try again."
        ),
        "fi": (
            "Ei voitu tarkistaa, seuraako git laiteavainta. "
            "Varmista, että git on asennettu ja toimii, ja yritä uudelleen."
        ),
    },
    "env.git-entry-broken": {
        "ru": (
            "git не принимает {path}: это сломанный .git (например, испорчен файл "
            "HEAD или файл worktree указывает на папку, которой нет). Пока он есть, "
            "нельзя проверить, отслеживает ли git ключ устройства. Почините или "
            "удалите {path} и повторите."
        ),
        "en": (
            "git does not accept {path}: it is a broken .git (for example, a damaged "
            "HEAD file or a worktree file that points to a missing folder). While it "
            "is there, the kit cannot check whether git tracks the device key. Repair "
            "or remove {path}, then try again."
        ),
        "fi": (
            "git ei hyväksy kohdetta {path}: se on rikkinäinen .git (esimerkiksi "
            "vioittunut HEAD-tiedosto tai worktree-tiedosto, joka osoittaa puuttuvaan "
            "kansioon). Niin kauan kuin se on olemassa, paketti ei voi tarkistaa, "
            "seuraako git laiteavainta. Korjaa tai poista {path} ja yritä uudelleen."
        ),
    },
    "env.kit-version": {
        "ru": (
            "У набора неверный номер версии: нужен вид x.y.z длиной не больше 32 "
            "символов. Переустановите набор."
        ),
        "en": (
            "The kit has an invalid version number: it must look like x.y.z and be "
            "at most 32 characters long. Reinstall the kit."
        ),
        "fi": (
            "Paketin versionumero on virheellinen: sen on oltava muotoa x.y.z ja "
            "enintään 32 merkkiä pitkä. Asenna paketti uudelleen."
        ),
    },
    "env.home-relative": {
        "ru": (
            "PYCOURSE_HOME должен быть абсолютным путём, например "
            '"$HOME/pycourse-settings". Знак ~ внутри кавычек не раскрывается: '
            'вместо "~/папка" напишите "$HOME/папка" или уберите PYCOURSE_HOME, и '
            "набор возьмёт папку по умолчанию."
        ),
        "en": (
            "PYCOURSE_HOME must be an absolute path, such as "
            '"$HOME/pycourse-settings". A ~ inside quotes is not expanded: write '
            '"$HOME/folder" instead of "~/folder", or unset PYCOURSE_HOME to use the '
            "default folder."
        ),
        "fi": (
            "PYCOURSE_HOME-muuttujan on oltava absoluuttinen polku, esimerkiksi "
            '"$HOME/pycourse-settings". Lainausmerkkien sisällä ~ ei laajennu: '
            'kirjoita "$HOME/kansio" eikä "~/kansio", tai poista PYCOURSE_HOME, '
            "jolloin paketti käyttää oletuskansiota."
        ),
    },
    "env.home-unusable": {
        "ru": (
            "Набор не может использовать папку настроек {path}: часть этого пути не "
            "папка (например, файл) или её нельзя открыть. Исправьте путь в "
            "PYCOURSE_HOME или уберите эту переменную."
        ),
        "en": (
            "The kit cannot use the settings folder {path}: a part of this path is "
            "not a folder (a file, say) or cannot be opened. Fix the path in "
            "PYCOURSE_HOME or unset it."
        ),
        "fi": (
            "Paketti ei voi käyttää asetuskansiota {path}: osa polusta ei ole kansio "
            "(vaan esimerkiksi tiedosto) tai sitä ei voi avata. Korjaa polku "
            "PYCOURSE_HOME-muuttujassa tai poista muuttuja."
        ),
    },
    "env.home-unusable-xdg": {
        "ru": (
            "Набор не может использовать папку настроек {path}: часть этого пути не "
            "папка (например, файл) или её нельзя открыть. Путь взят из "
            "XDG_CONFIG_HOME: исправьте его или уберите эту переменную, либо укажите "
            "другую папку в PYCOURSE_HOME."
        ),
        "en": (
            "The kit cannot use the settings folder {path}: a part of this path is "
            "not a folder (a file, say) or cannot be opened. The path comes from "
            "XDG_CONFIG_HOME: fix it or unset it, or set PYCOURSE_HOME to another "
            "folder."
        ),
        "fi": (
            "Paketti ei voi käyttää asetuskansiota {path}: osa polusta ei ole kansio "
            "(vaan esimerkiksi tiedosto) tai sitä ei voi avata. Polku tulee "
            "XDG_CONFIG_HOME-muuttujasta: korjaa tai poista se, tai aseta "
            "PYCOURSE_HOME-muuttujaan toinen kansio."
        ),
    },
    "env.home-unusable-default": {
        "ru": (
            "Набор не может использовать папку настроек {path}: часть этого пути не "
            "папка (например, файл) или её нельзя открыть. Это папка по умолчанию "
            "~/.config/python-course: исправьте этот путь или укажите другую папку "
            "в PYCOURSE_HOME."
        ),
        "en": (
            "The kit cannot use the settings folder {path}: a part of this path is "
            "not a folder (a file, say) or cannot be opened. This is the default "
            "folder ~/.config/python-course: fix this path or set PYCOURSE_HOME to "
            "another folder."
        ),
        "fi": (
            "Paketti ei voi käyttää asetuskansiota {path}: osa polusta ei ole kansio "
            "(vaan esimerkiksi tiedosto) tai sitä ei voi avata. Tämä on "
            "oletuskansio ~/.config/python-course: korjaa tämä polku tai aseta "
            "PYCOURSE_HOME-muuttujaan toinen kansio."
        ),
    },
    "env.unexpected": {
        "ru": "Непредвиденная ошибка. Подробности покажет запуск с PYCOURSE_DEBUG=1.",
        "en": "Unexpected error. Run with PYCOURSE_DEBUG=1 to see the details.",
        "fi": "Odottamaton virhe. Näet lisätiedot, kun asetat PYCOURSE_DEBUG=1.",
    },
    # Local state.
    "security.home-unsafe": {
        "ru": (
            "Папка настроек {path} небезопасна, поэтому набор её не открывает. "
            "Это должна быть настоящая папка (не символическая ссылка), она должна "
            "принадлежать вам, и другие пользователи не должны иметь права записи "
            "в неё. Например: chmod 700 {path}"
        ),
        "en": (
            "The settings folder {path} is not safe, so the kit does not open it. It "
            "must be a real folder (not a symbolic link), owned by you, and other "
            "users must not be able to write to it. For example: chmod 700 {path}"
        ),
        "fi": (
            "Asetuskansio {path} ei ole turvallinen, joten paketti ei avaa sitä. "
            "Sen on oltava oikea kansio (ei symbolinen linkki), sinun omistamasi, "
            "eivätkä muut käyttäjät saa voida kirjoittaa siihen. "
            "Esimerkiksi: chmod 700 {path}"
        ),
    },
    "state.corrupt": {
        "ru": (
            "Файл состояния {file} повреждён, поэтому он не изменён. Чтобы отложить "
            "его в резервную копию и начать новый, выполните: "
            "uv run pycourse repair-state"
        ),
        "en": (
            "The state file {file} is damaged, so it was left untouched. To move it "
            "aside and start a new one, run: uv run pycourse repair-state"
        ),
        "fi": (
            "Tilatiedosto {file} on vioittunut, joten siihen ei koskettu. Siirrä se "
            "varmuuskopioksi ja aloita uusi komennolla: uv run pycourse repair-state"
        ),
    },
    "state.older-schema": {
        "ru": (
            "Файл состояния {file} записан более старой версией набора (схема "
            "{schema}), а эта версия читает только схему {current} и не переводит "
            "старые файлы, поэтому он не изменён. Команда uv run pycourse "
            "repair-state сохранит его как резервную копию и начнёт новое состояние "
            "с пустой очередью: неотправленные результаты останутся только в копии, "
            "а устройство нужно будет привязать заново."
        ),
        "en": (
            "The state file {file} was written by an older kit (schema {schema}), "
            "and this kit reads only schema {current} and does not convert old "
            "files, so it was left untouched. The command uv run pycourse "
            "repair-state keeps it as a backup and starts a new state with an empty "
            "queue: results that were not sent stay only in the backup, and the "
            "device has to be linked again."
        ),
        "fi": (
            "Tilatiedosto {file} on vanhemman paketin kirjoittama (skeema {schema}), "
            "ja tämä paketti lukee vain skeemaa {current} eikä muunna vanhoja "
            "tiedostoja, joten siihen ei koskettu. Komento uv run pycourse "
            "repair-state säilyttää sen varmuuskopiona ja aloittaa uuden tilan "
            "tyhjällä jonolla: lähettämättömät tulokset jäävät vain varmuuskopioon, "
            "ja laite on yhdistettävä uudelleen."
        ),
    },
    "state.newer-schema": {
        "ru": (
            "Файл состояния {file} записан более новой версией набора (схема "
            "{schema}, эта версия знает только схему {current}), поэтому он не "
            "изменён. Обновите набор. Команда uv run pycourse repair-state тоже "
            "поможет, но начнёт новое состояние с пустой очередью, а старый файл "
            "останется только в резервной копии."
        ),
        "en": (
            "The state file {file} was written by a newer kit (schema {schema}, this "
            "kit knows only schema {current}), so it was left untouched. Update the "
            "kit. The command uv run pycourse repair-state also works, but it starts "
            "a new state with an empty queue and keeps the old file only as a backup."
        ),
        "fi": (
            "Tilatiedosto {file} on uudemman paketin kirjoittama (skeema {schema}, "
            "tämä paketti tuntee vain skeeman {current}), joten siihen ei koskettu. "
            "Päivitä paketti. Komento uv run pycourse repair-state toimii myös, mutta "
            "se aloittaa uuden tilan tyhjällä jonolla ja säilyttää vanhan tiedoston "
            "vain varmuuskopiona."
        ),
    },
    "state.repaired": {
        "ru": "Старый файл состояния сохранён как {backup}, создан новый.",
        "en": "The old state file was saved as {backup} and a new one was created.",
        "fi": "Vanha tilatiedosto tallennettiin nimellä {backup} ja uusi luotiin.",
    },
    "state.nothing-to-repair": {
        "ru": "Файл состояния в порядке, восстанавливать нечего.",
        "en": "The state file is fine, there is nothing to repair.",
        "fi": "Tilatiedosto on kunnossa, korjattavaa ei ole.",
    },
    # Exit code 6 and linking.
    "link.prompt": {
        "ru": (
            "Вставьте ключ устройства со страницы профиля и нажмите Enter (ключ не "
            "виден):"
        ),
        "en": (
            "Paste the device key from your profile page and press Enter (it stays "
            "hidden):"
        ),
        "fi": "Liitä laiteavain profiilisivultasi ja paina Enter (avain ei näy):",
    },
    "link.done": {
        "ru": "Устройство привязано к аккаунту {login}.",
        "en": "This device is now linked to {login}.",
        "fi": "Laite on nyt yhdistetty tiliin {login}.",
    },
    "link.rejected": {
        "ru": (
            "Сервер не принял этот ключ. Проверьте, что ключ скопирован целиком "
            "и не отозван. Ключ не сохранён."
        ),
        "en": (
            "The server did not accept this key. Check that you copied the whole key "
            "and that it is not revoked. The key was not saved."
        ),
        "fi": (
            "Palvelin ei hyväksynyt tätä avainta. Tarkista, että kopioit koko avaimen "
            "eikä sitä ole peruttu. Avainta ei tallennettu."
        ),
    },
    "link.unavailable": {
        "ru": "Сервер недоступен, ключ не проверен и не сохранён. Повторите позже.",
        "en": "The server cannot be reached, so the key was not checked or saved. "
        "Try again later.",
        "fi": (
            "Palvelimeen ei saada yhteyttä, joten avainta ei tarkistettu eikä "
            "tallennettu. Yritä myöhemmin uudelleen."
        ),
    },
    "link.not-configured": {
        "ru": "Адрес сервера не настроен, поэтому привязать устройство пока нельзя.",
        "en": "No server address is set, so the device cannot be linked yet.",
        "fi": (
            "Palvelimen osoitetta ei ole asetettu, joten laitetta ei voi vielä "
            "yhdistää."
        ),
    },
    "link.not-saved": {
        "ru": (
            "Привязку не удалось сохранить, прежний ключ и прежняя привязка "
            "остались как были. Проверьте, что на диске есть место и папка {home} "
            "доступна для записи, и повторите."
        ),
        "en": (
            "The link could not be saved; the previous key and link are unchanged. "
            "Check that the disk has free space and that {home} is writable, then "
            "try again."
        ),
        "fi": (
            "Yhdistämistä ei voitu tallentaa, aiempi avain ja yhdistäminen ovat "
            "ennallaan. Tarkista, että levyllä on tilaa ja kansioon {home} voi "
            "kirjoittaa, ja yritä uudelleen."
        ),
    },
    "link.not-saved-key-removed": {
        "ru": (
            "Привязку не удалось сохранить. Прежний файл ключа нельзя было прочитать, "
            "поэтому вернуть его нельзя: новый ключ удалён. Проверьте место на диске "
            "и права на папку {home} и выполните: uv run pycourse link"
        ),
        "en": (
            "The link could not be saved. The previous key file could not be read, "
            "so it cannot be put back: the new key was removed. Check the free disk "
            "space and the permissions of {home}, then run: uv run pycourse link"
        ),
        "fi": (
            "Yhdistämistä ei voitu tallentaa. Aiempaa avaintiedostoa ei voitu lukea, "
            "joten sitä ei voi palauttaa: uusi avain poistettiin. Tarkista levytila "
            "ja kansion {home} oikeudet ja aja: uv run pycourse link"
        ),
    },
    "link.key-restore-failed": {
        "ru": (
            "Привязку не удалось сохранить, и прежний ключ тоже не удалось вернуть, "
            "поэтому ключ и привязка сейчас не совпадают. Проверьте место на диске "
            "и права на папку {home} и выполните: uv run pycourse link"
        ),
        "en": (
            "The link could not be saved, and the previous key could not be put back "
            "either, so the key and the link do not match now. Check the free disk "
            "space and the permissions of {home}, then run: uv run pycourse link"
        ),
        "fi": (
            "Yhdistämistä ei voitu tallentaa, eikä aiempaa avainta voitu palauttaa, "
            "joten avain ja yhdistäminen eivät nyt täsmää. Tarkista levytila ja "
            "kansion {home} oikeudet ja aja: uv run pycourse link"
        ),
    },
    "link.not-synced": {
        "ru": (
            "Устройство привязано к аккаунту {login}, ключ и привязка совпадают, "
            "но папку {home} не удалось сбросить на диск. Если компьютер выключится "
            "прямо сейчас, привязка может пропасть: тогда выполните uv run pycourse "
            "link ещё раз."
        ),
        "en": (
            "This device is linked to {login} and the key matches the link, but "
            "{home} could not be flushed to disk. If the computer stops right now, "
            "the link may be lost: then run uv run pycourse link again."
        ),
        "fi": (
            "Laite on yhdistetty tiliin {login} ja avain vastaa yhdistämistä, mutta "
            "kansiota {home} ei voitu kirjoittaa levylle. Jos kone sammuu juuri nyt, "
            "yhdistäminen voi kadota: aja silloin uv run pycourse link uudelleen."
        ),
    },
    "link.send-failed": {
        "ru": (
            "Устройство привязано, но отправить очередь сейчас не удалось. "
            "Результаты остались в очереди, позже запустите uv run pycourse send."
        ),
        "en": (
            "The device is linked, but the queue could not be sent right now. "
            "Results stay in the queue; run uv run pycourse send later."
        ),
        "fi": (
            "Laite on yhdistetty, mutta jonoa ei voitu lähettää nyt. "
            "Tulokset jäävät jonoon, joten aja myöhemmin uv run pycourse send."
        ),
    },
    "link.required": {
        "ru": (
            "Устройство не привязано. "
            "Создайте ключ в профиле на сайте и выполните: uv run pycourse link"
        ),
        "en": (
            "This device is not linked. "
            "Create a key in your profile on the site and run: uv run pycourse link"
        ),
        "fi": (
            "Tätä laitetta ei ole yhdistetty. "
            "Luo avain profiilissasi sivustolla ja aja: uv run pycourse link"
        ),
    },
    "unlink.done": {
        "ru": "Привязка снята, файл ключа удалён. Локальные результаты сохранены.",
        "en": (
            "The device is unlinked and the key file is deleted. Local results are "
            "kept."
        ),
        "fi": (
            "Laitteen yhdistäminen ja avaintiedosto on poistettu. Paikalliset tulokset "
            "säilyvät."
        ),
    },
    "unlink.not-linked": {
        "ru": "Устройство и так не привязано.",
        "en": "This device is not linked.",
        "fi": "Tätä laitetta ei ole yhdistetty.",
    },
    "unlink.consent-dropped": {
        "ru": (
            "Согласие на работу с тьютором, данное до привязки, удалено: перед "
            "следующей командой тьютора снова появится уведомление."
        ),
        "en": (
            "The tutor consent given on this device before any link is removed: the "
            "notice is shown again before the next tutor command."
        ),
        "fi": (
            "Ennen yhdistämistä tällä laitteella annettu suostumus tutorin käyttöön on "
            "poistettu: ilmoitus näytetään uudelleen ennen seuraavaa tutorin komentoa."
        ),
    },
    "unlink.key-not-removed": {
        "ru": (
            "Привязка снята, но файл ключа {path} удалить не удалось. Удалите его "
            "вручную или отзовите ключ в профиле на сайте. Локальные результаты "
            "сохранены."
        ),
        "en": (
            "The device is unlinked, but the key file {path} could not be deleted. "
            "Delete it by hand or revoke the key in your profile on the site. Local "
            "results are kept."
        ),
        "fi": (
            "Laitteen yhdistäminen on poistettu, mutta avaintiedostoa {path} ei voitu "
            "poistaa. Poista se itse tai peru avain profiilissasi sivustolla. "
            "Paikalliset tulokset säilyvät."
        ),
    },
    "unlink.not-synced": {
        "ru": (
            "Папку {home} не удалось сбросить на диск. Если компьютер выключится "
            "прямо сейчас, привязка может вернуться: тогда выполните uv run pycourse "
            "unlink ещё раз."
        ),
        "en": (
            "{home} could not be flushed to disk. If the computer stops right now, "
            "the link may come back: then run uv run pycourse unlink again."
        ),
        "fi": (
            "Kansiota {home} ei voitu kirjoittaa levylle. Jos kone sammuu juuri nyt, "
            "yhdistäminen voi palata: aja silloin uv run pycourse unlink uudelleen."
        ),
    },
    "lang.saved": {
        "ru": "Язык сохранён: {locale}.",
        "en": "Language saved: {locale}.",
        "fi": "Kieli tallennettu: {locale}.",
    },
    # Hints and starting an exercise.
    "hint.text": {
        "ru": "Подсказка {number} из {total}: {text}",
        "en": "Hint {number} of {total}: {text}",
        "fi": "Vihje {number}/{total}: {text}",
    },
    "hint.none": {
        "ru": "Для упражнения {exercise} подсказок нет.",
        "en": "There are no hints for {exercise}.",
        "fi": "Tehtävälle {exercise} ei ole vihjeitä.",
    },
    "hint.marked": {
        "ru": "Использование подсказки для {exercise} отмечено.",
        "en": "Hint use recorded for {exercise}.",
        "fi": "Vihjeen käyttö kirjattu tehtävälle {exercise}.",
    },
    "start.copied": {
        "ru": "Скопировано файлов в {path}: {count}.",
        "en": "Files copied to {path}: {count}.",
        "fi": "Kansioon {path} kopioituja tiedostoja: {count}.",
    },
    "start.skipped": {
        "ru": "Уже были на месте и не перезаписаны: {count}.",
        "en": "Already there and not overwritten: {count}.",
        "fi": "Jo olemassa, ei korvattu: {count}.",
    },
    "start.next": {
        "ru": (
            "Когда будете готовы, запустите проверку: uv run pycourse check {exercise}"
        ),
        "en": "When you are ready, run the check: uv run pycourse check {exercise}",
        "fi": "Kun olet valmis, aja tarkistus: uv run pycourse check {exercise}",
    },
    # Status.
    "status.linked": {
        "ru": "Устройство привязано: {login} (GitHub id {github_id}).",
        "en": "Device linked: {login} (GitHub id {github_id}).",
        "fi": "Laite yhdistetty: {login} (GitHub id {github_id}).",
    },
    "status.not-linked": {
        "ru": "Устройство не привязано.",
        "en": "Device not linked.",
        "fi": "Laitetta ei ole yhdistetty.",
    },
    "status.origin-mismatch": {
        "ru": (
            "Привязка сделана для другого адреса сервера: события не отправляются, "
            "пока вы не привяжете устройство заново: uv run pycourse link"
        ),
        "en": (
            "The link was made for another server address: events are not sent "
            "until you link the device again: uv run pycourse link"
        ),
        "fi": (
            "Yhdistäminen tehtiin toiseen palvelinosoitteeseen: tapahtumia ei "
            "lähetetä, ennen kuin yhdistät laitteen uudelleen: uv run pycourse link"
        ),
    },
    "status.api-configured": {
        "ru": "Сервер настроен.",
        "en": "Server configured.",
        "fi": "Palvelin on asetettu.",
    },
    "status.api-not-configured": {
        "ru": "Сервер не настроен.",
        "en": "Server not configured.",
        "fi": "Palvelinta ei ole asetettu.",
    },
    "status.passed": {
        "ru": "Пройдено упражнений: {count}.",
        "en": "Exercises passed: {count}.",
        "fi": "Läpäistyjä tehtäviä: {count}.",
    },
    "status.pending": {
        "ru": "Событий в очереди на отправку: {count}.",
        "en": "Events waiting to be sent: {count}.",
        "fi": "Lähetystä odottavia tapahtumia: {count}.",
    },
    "status.result": {
        "ru": "{date} {exercise}: {delivery}",
        "en": "{date} {exercise}: {delivery}",
        "fi": "{date} {exercise}: {delivery}",
    },
    "delivery.pending": {
        "ru": "ждёт отправки",
        "en": "waiting to be sent",
        "fi": "odottaa lähetystä",
    },
    "delivery.stored": {
        "ru": "сохранено на сервере",
        "en": "saved on the server",
        "fi": "tallennettu palvelimelle",
    },
    "delivery.duplicate": {
        "ru": "уже было на сервере",
        "en": "already on the server",
        "fi": "oli jo palvelimella",
    },
    "delivery.unknown-exercise": {
        "ru": "сервер не знает это упражнение",
        "en": "the server does not know this exercise",
        "fi": "palvelin ei tunne tätä tehtävää",
    },
    "delivery.rejected": {
        "ru": "отклонено сервером",
        "en": "rejected by the server",
        "fi": "palvelin hylkäsi",
    },
    "delivery.skipped": {
        "ru": "не отправлено, пропущено вами",
        "en": "not sent, skipped by you",
        "fi": "ei lähetetty, ohitit sen itse",
    },
    # Warnings printed by check and status.
    # The key is chosen by what is missing first: a server origin (linking needs a
    # server), then a link.
    "queue.stale.not-configured": {
        "ru": (
            "В очереди есть события старше 48 часов: {count}. Адрес сервера курса "
            "не настроен, поэтому их некуда отправить. Сервер засчитывает день серии, "
            "только если событие пришло не позже чем через 72 часа. Задайте адрес "
            "в переменной окружения PYCOURSE_API_ORIGIN или в поле api_origin файла "
            "kit.toml в корне набора, привяжите устройство, если ещё не привязали "
            "(uv run pycourse link), и выполните: uv run pycourse send"
        ),
        "en": (
            "Events waiting longer than 48 hours: {count}. No course server address "
            "is set, so there is nowhere to send them. The server counts a streak day "
            "only if the event arrives within 72 hours. Set the address in the "
            "PYCOURSE_API_ORIGIN environment variable or in the api_origin field of "
            "kit.toml in the kit root, link the device if you have not yet "
            "(uv run pycourse link), then run: uv run pycourse send"
        ),
        "fi": (
            "Yli 48 tuntia jonossa olleita tapahtumia: {count}. Kurssin palvelimen "
            "osoitetta ei ole asetettu, joten niitä ei voi lähettää minnekään. "
            "Palvelin laskee päivän putkeen vain, jos tapahtuma saapuu 72 tunnin "
            "kuluessa. Aseta osoite ympäristömuuttujaan PYCOURSE_API_ORIGIN tai "
            "paketin juuren kit.toml-tiedoston kenttään api_origin, yhdistä laite, "
            "jos et ole vielä tehnyt sitä (uv run pycourse link), ja aja sitten: "
            "uv run pycourse send"
        ),
    },
    "queue.stale.not-linked": {
        "ru": (
            "В очереди есть события старше 48 часов: {count}. Устройство не привязано "
            "к аккаунту. Сервер засчитывает день серии, только если событие пришло "
            "не позже чем через 72 часа, поэтому привяжите устройство поскорее: "
            "uv run pycourse link"
        ),
        "en": (
            "Events waiting longer than 48 hours: {count}. The device is not linked "
            "to an account. The server counts a streak day only if the event arrives "
            "within 72 hours, so link the device soon: uv run pycourse link"
        ),
        "fi": (
            "Yli 48 tuntia jonossa olleita tapahtumia: {count}. Laitetta ei ole "
            "yhdistetty tiliin. Palvelin laskee päivän putkeen vain, jos tapahtuma "
            "saapuu 72 tunnin kuluessa, joten yhdistä laite pian: uv run pycourse link"
        ),
    },
    "queue.foreign": {
        "ru": (
            "События другого аккаунта: {count}. С текущим ключом они не отправляются; "
            "чтобы отправить их, привяжите устройство к тому аккаунту."
        ),
        "en": (
            "Events of another account: {count}. They are never sent with the current "
            "key; link the device to that account to send them."
        ),
        "fi": (
            "Toisen tilin tapahtumia: {count}. Niitä ei lähetetä nykyisellä avaimella; "
            "lähetä ne yhdistämällä laite siihen tiliin."
        ),
    },
    "queue.other-origin": {
        "ru": (
            "Ваши события для другого адреса сайта курса: {count}. На текущий адрес "
            "они не отправляются; чтобы отправить их, привяжите устройство "
            "к тому сайту."
        ),
        "en": (
            "Your events for another course site address: {count}. They are never sent "
            "to the current address; link the device to that site to send them."
        ),
        "fi": (
            "Tapahtumasi toiseen kurssisivuston osoitteeseen: {count}. Niitä ei "
            "lähetetä nykyiseen osoitteeseen; lähetä ne yhdistämällä laite siihen "
            "sivustoon."
        ),
    },
    "key.not-ignored": {
        "ru": (
            "Файл ключа device-key лежит внутри рабочей копии git и не игнорируется. "
            "Добавьте его в .gitignore, чтобы git add -A никогда его не закоммитил."
        ),
        "en": (
            "The device-key file is inside a git work tree and is not ignored. "
            "Add it to .gitignore so that git add -A never commits it."
        ),
        "fi": (
            "device-key-tiedosto on git-työpuun sisällä, eikä git jätä sitä huomiotta. "
            "Lisää se .gitignore-tiedostoon, jottei git add -A koskaan tallenna sitä."
        ),
    },
    # Exit code 7 and the tutor.
    "tutor.privacy": {
        "ru": (
            "Перед работой с тьютором: тьютор в Claude Code отправляет ваш код, "
            "файлы набора и текст разговора своему провайдеру модели. Сайт курса "
            "и набор сами ничего модели не отправляют.\n"
            "Весь курс можно пройти без тьютора, по авторским подсказкам: "
            "uv run pycourse hint ID_УПРАЖНЕНИЯ\n"
            "Согласие хранится только на этом компьютере. Отозвать его: "
            "uv run pycourse tutor-consent --revoke\n"
            "Если вы согласны, выполните сами в терминале: "
            "uv run pycourse tutor-consent --accept"
        ),
        "en": (
            "Before you use the tutor: the Claude Code tutor sends your code, "
            "the kit files and the conversation to its model provider. The course "
            "site and the kit never send anything to a model themselves.\n"
            "You can finish the whole course without the tutor, using the authored "
            "hints: uv run pycourse hint EXERCISE_ID\n"
            "Your consent is stored only on this computer. To withdraw it, run: "
            "uv run pycourse tutor-consent --revoke\n"
            "If you agree, run this yourself in the terminal: "
            "uv run pycourse tutor-consent --accept"
        ),
        "fi": (
            "Ennen tutorin käyttöä: Claude Coden tutor lähettää koodisi, paketin "
            "tiedostot ja keskustelun mallin tarjoajalle. Kurssin sivusto ja paketti "
            "eivät itse lähetä mallille mitään.\n"
            "Koko kurssin voi suorittaa ilman tutoria kurssin tekijöiden vihjeiden "
            "avulla: uv run pycourse hint TEHTÄVÄN_ID\n"
            "Suostumus tallennetaan vain tälle koneelle. Peru se komennolla: "
            "uv run pycourse tutor-consent --revoke\n"
            "Jos hyväksyt, aja itse terminaalissa: "
            "uv run pycourse tutor-consent --accept"
        ),
    },
    "tutor.consent-given": {
        "ru": "Согласие на работу с тьютором уже дано.",
        "en": "Consent for the tutor is already given.",
        "fi": "Suostumus tutorin käyttöön on jo annettu.",
    },
    "tutor.consent-accepted": {
        "ru": (
            "Согласие записано. Теперь можно пользоваться командами тьютора в Claude "
            "Code."
        ),
        "en": "Consent recorded. You can now use the tutor commands in Claude Code.",
        "fi": (
            "Suostumus tallennettu. Voit nyt käyttää tutorin komentoja Claude Codessa."
        ),
    },
    "tutor.consent-revoked": {
        "ru": (
            "Согласие на работу с тьютором отозвано. Перед следующей командой "
            "тьютора снова появится уведомление."
        ),
        "en": (
            "Consent for the tutor is withdrawn. The notice is shown again before "
            "the next tutor command."
        ),
        "fi": (
            "Suostumus tutorin käyttöön on peruttu. Ilmoitus näytetään uudelleen "
            "ennen seuraavaa tutorin komentoa."
        ),
    },
    "tutor.consent-none": {
        "ru": "Согласие на работу с тьютором не дано, отзывать нечего.",
        "en": "No consent for the tutor is given, so there is nothing to withdraw.",
        "fi": (
            "Suostumusta tutorin käyttöön ei ole annettu, joten perumista ei tarvita."
        ),
    },
    # Doctor check labels; the CLI prefixes each with "ok" or "fail".
    "doctor.python": {
        "ru": "версия Python 3.15",
        "en": "Python version 3.15",
        "fi": "Python-versio 3.15",
    },
    "doctor.index": {
        "ru": "course/index.json читается, версия набора совпадает",
        "en": "course/index.json is readable and matches the kit version",
        "fi": "course/index.json on luettavissa ja vastaa paketin versiota",
    },
    "doctor.exercises": {
        "ru": "каталоги упражнений на месте",
        "en": "exercise folders are in place",
        "fi": "tehtäväkansiot ovat paikallaan",
    },
    "doctor.imports": {
        "ru": "pytest и mcp импортируются",
        "en": "pytest and mcp can be imported",
        "fi": "pytest ja mcp voidaan tuoda",
    },
    "doctor.git": {
        "ru": "git доступен",
        "en": "git is available",
        "fi": "git on käytettävissä",
    },
    "doctor.git-missing": {
        "ru": (
            "git не найден или не запускается (git --version завершился с ошибкой). "
            "Установите git (на macOS: xcode-select --install), чтобы набор мог "
            "проверять, что ключ не попадёт в репозиторий."
        ),
        "en": (
            "git was not found or does not run (git --version failed). Install git "
            "(on macOS: xcode-select --install) so that the kit can make sure "
            "the key never ends up in a repository."
        ),
        "fi": (
            "gitiä ei löytynyt tai se ei käynnisty (git --version epäonnistui). "
            "Asenna git (macOS:ssä: xcode-select --install), jotta paketti voi "
            "varmistaa, ettei avain päädy repositorioon."
        ),
    },
    # Command help.
    "help.description": {
        "ru": (
            "Учебный набор курса Python: проверка упражнений и синхронизация прогресса."
        ),
        "en": "Python course kit: check exercises and sync your progress.",
        "fi": "Python-kurssin paketti: tarkista tehtävät ja synkronoi edistymisesi.",
    },
    "help.lang": {
        "ru": "язык вывода",
        "en": "output language",
        "fi": "tulosteen kieli",
    },
    "help.exercise-id": {
        "ru": "id упражнения",
        "en": "exercise id",
        "fi": "tehtävän tunnus",
    },
    "help.check": {
        "ru": "проверить упражнение",
        "en": "check an exercise",
        "fi": "tarkista tehtävä",
    },
    "help.offline": {
        "ru": "не отправлять результат на сервер",
        "en": "do not send the result to the server",
        "fi": "älä lähetä tulosta palvelimelle",
    },
    "help.start": {
        "ru": "скопировать начальные файлы упражнения в work/",
        "en": "copy the starter files of an exercise into work/",
        "fi": "kopioi tehtävän aloitustiedostot kansioon work/",
    },
    "help.scaffold": {
        "ru": "взять файлы scaffold/ вместо starter/",
        "en": "use the scaffold/ files instead of starter/",
        "fi": "käytä scaffold/-tiedostoja starter/-tiedostojen sijaan",
    },
    "help.status": {
        "ru": "показать локальные результаты и состояние привязки",
        "en": "show local results and the link status",
        "fi": "näytä paikalliset tulokset ja yhdistämisen tila",
    },
    "help.json": {
        "ru": "вывод в формате JSON",
        "en": "print JSON",
        "fi": "tulosta JSON-muodossa",
    },
    "help.where": {
        "ru": "показать пути к условию и рабочей папке",
        "en": "show where the task text and the work folder are",
        "fi": "näytä tehtävänannon ja työkansion sijainti",
    },
    "help.hint": {
        "ru": "показать следующую подсказку",
        "en": "show the next hint",
        "fi": "näytä seuraava vihje",
    },
    "help.mark-only": {
        "ru": "только отметить, что подсказка использована",
        "en": "only record that a hint was used",
        "fi": "kirjaa vain, että vihjettä käytettiin",
    },
    "help.link": {
        "ru": "привязать устройство ключом из профиля",
        "en": "link this device with a key from your profile",
        "fi": "yhdistä laite profiilisi avaimella",
    },
    "help.unlink": {
        "ru": "снять привязку и удалить файл ключа",
        "en": "unlink this device and delete the key file",
        "fi": "poista laitteen yhdistäminen ja avaintiedosto",
    },
    "help.repair-state": {
        "ru": "отложить повреждённый файл состояния и начать новый",
        "en": "move a damaged state file aside and start a new one",
        "fi": "siirrä vioittunut tilatiedosto sivuun ja aloita uusi",
    },
    "help.send": {
        "ru": "отправить события из очереди",
        "en": "send the queued events",
        "fi": "lähetä jonossa olevat tapahtumat",
    },
    "help.skip-refused": {
        "ru": (
            "убрать из очереди события, которые прокси отклонил небольшим ответом 413 "
            "при прошлой отправке, и отправить остальные"
        ),
        "en": (
            "drop the events a proxy refused with a small 413 in an earlier send, "
            "then send the rest"
        ),
        "fi": (
            "poista jonosta tapahtumat, jotka välityspalvelin hylkäsi pienellä "
            "413-vastauksella aiemmassa lähetyksessä, ja lähetä loput"
        ),
    },
    "help.lang-command": {
        "ru": "сохранить язык вывода",
        "en": "save the output language",
        "fi": "tallenna tulosteen kieli",
    },
    "help.tutor-consent": {
        "ru": "проверить, дать или отозвать согласие на работу с тьютором",
        "en": "check, give or withdraw consent for the tutor",
        "fi": "tarkista, anna tai peru suostumus tutorin käyttöön",
    },
    "help.accept": {
        "ru": "дать согласие (выполняйте сами, а не через тьютора)",
        "en": "give consent (run it yourself, not through the tutor)",
        "fi": "anna suostumus (aja itse, älä tutorin kautta)",
    },
    "help.revoke": {
        "ru": "отозвать согласие на этом компьютере",
        "en": "withdraw the consent on this computer",
        "fi": "peru suostumus tällä koneella",
    },
    "help.doctor": {
        "ru": "проверить окружение набора",
        "en": "check the kit environment",
        "fi": "tarkista paketin ympäristö",
    },
    "help.usage-prefix": {
        "ru": "использование: ",
        "en": "usage: ",
        "fi": "käyttö: ",
    },
    "help.help": {
        "ru": "показать эту справку и выйти",
        "en": "show this help and exit",
        "fi": "näytä tämä ohje ja lopeta",
    },
    "help.options": {
        "ru": "параметры",
        "en": "options",
        "fi": "valitsimet",
    },
    "help.arguments": {
        "ru": "аргументы",
        "en": "arguments",
        "fi": "argumentit",
    },
    "help.commands": {
        "ru": "команды",
        "en": "commands",
        "fi": "komennot",
    },
    # Command line parsing errors (exit code 2).
    "usage.error": {
        "ru": "pycourse: ошибка: {message}",
        "en": "pycourse: error: {message}",
        "fi": "pycourse: virhe: {message}",
    },
    "usage.invalid-choice": {
        "ru": "значение {value} не подходит, возможные варианты: {choices}",
        "en": "{value} is not a valid choice, use one of: {choices}",
        "fi": "{value} ei kelpaa, valitse jokin näistä: {choices}",
    },
    "usage.required": {
        "ru": "не хватает аргументов: {names}",
        "en": "missing arguments: {names}",
        "fi": "argumentteja puuttuu: {names}",
    },
    "usage.unrecognized": {
        "ru": "лишние или неизвестные аргументы: {args}",
        "en": "unknown or extra arguments: {args}",
        "fi": "tuntemattomia tai ylimääräisiä argumentteja: {args}",
    },
    "usage.expected-value": {
        "ru": "после {argument} нужно указать значение",
        "en": "{argument} needs a value",
        "fi": "{argument} tarvitsee arvon",
    },
    "usage.not-allowed-with": {
        "ru": "{argument} нельзя указывать вместе с {other}",
        "en": "{argument} cannot be used together with {other}",
        "fi": "{argument} ei käy yhdessä valitsimen {other} kanssa",
    },
    "usage.generic": {
        "ru": "команда записана неверно ({detail})",
        "en": "the command line is not valid ({detail})",
        "fi": "komento on kirjoitettu väärin ({detail})",
    },
    "usage.see-help": {
        "ru": "Список команд: uv run pycourse --help",
        "en": "See the commands: uv run pycourse --help",
        "fi": "Komennot näet näin: uv run pycourse --help",
    },
    # Labels of the text `where` output; `where --json` keeps the field names.
    "where.id": {
        "ru": "Упражнение",
        "en": "Exercise",
        "fi": "Tehtävä",
    },
    "where.module": {
        "ru": "Модуль",
        "en": "Module",
        "fi": "Moduuli",
    },
    "where.kind": {
        "ru": "Вид проверки",
        "en": "Check type",
        "fi": "Tarkistustapa",
    },
    "where.boss": {
        "ru": "Босс",
        "en": "Boss",
        "fi": "Pomo",
    },
    "where.locale": {
        "ru": "Язык",
        "en": "Language",
        "fi": "Kieli",
    },
    "where.course-dir": {
        "ru": "Папка упражнения",
        "en": "Exercise folder",
        "fi": "Tehtäväkansio",
    },
    "where.work-dir": {
        "ru": "Рабочая папка",
        "en": "Work folder",
        "fi": "Työkansio",
    },
    "where.readme": {
        "ru": "Условие",
        "en": "Task text",
        "fi": "Tehtävänanto",
    },
    "where.hints": {
        "ru": "Подсказок",
        "en": "Hints",
        "fi": "Vihjeitä",
    },
    "where.yes": {
        "ru": "да",
        "en": "yes",
        "fi": "kyllä",
    },
    "where.no": {
        "ru": "нет",
        "en": "no",
        "fi": "ei",
    },
    "link.no-hidden-input": {
        "ru": (
            "Этот терминал не умеет скрывать ввод, поэтому ключ не запрошен. "
            "Запустите команду в обычном терминале или скопируйте ключ и выполните: "
            "pbpaste | uv run pycourse link"
        ),
        "en": (
            "This terminal cannot hide what you type, so the key was not asked for. "
            "Run the command in a regular terminal, or copy the key and run: "
            "pbpaste | uv run pycourse link"
        ),
        "fi": (
            "Tämä pääte ei osaa piilottaa syötettä, joten avainta ei kysytty. "
            "Aja komento tavallisessa päätteessä tai kopioi avain ja aja: "
            "pbpaste | uv run pycourse link"
        ),
    },
    "check.send-failed": {
        "ru": (
            "Результат сохранён, но отправить его сейчас не удалось. "
            "Он остался в очереди, позже запустите uv run pycourse send."
        ),
        "en": (
            "The result is saved, but it could not be sent right now. "
            "It stays in the queue; run uv run pycourse send later."
        ),
        "fi": (
            "Tulos on tallennettu, mutta sitä ei voitu lähettää nyt. "
            "Se jää jonoon, joten aja myöhemmin uv run pycourse send."
        ),
    },
    # Settings folder and key permissions.
    "security.home-tightened": {
        "ru": (
            "Папка настроек {path} была открыта для чтения другим пользователям. "
            "Набор сделал её закрытой (chmod 700)."
        ),
        "en": (
            "The settings folder {path} was readable by other users. "
            "The kit made it private (chmod 700)."
        ),
        "fi": (
            "Muut käyttäjät pystyivät lukemaan asetuskansiota {path}. "
            "Paketti teki siitä yksityisen (chmod 700)."
        ),
    },
    "security.home-tighten-failed": {
        "ru": (
            "Папка настроек {path} открыта для чтения другим пользователям, и набор "
            "не смог это исправить, поэтому он её не использует. "
            "Выполните: chmod 700 {path}"
        ),
        "en": (
            "The settings folder {path} is readable by other users and the kit could "
            "not fix that, so it does not use it. Run: chmod 700 {path}"
        ),
        "fi": (
            "Muut käyttäjät voivat lukea asetuskansiota {path}, eikä paketti voinut "
            "korjata sitä, joten se ei käytä kansiota. Aja: chmod 700 {path}"
        ),
    },
    "security.home-shared": {
        "ru": (
            "Папку настроек {path} из PYCOURSE_HOME могут читать или открывать другие "
            "пользователи, поэтому набор её не использует. Права выбранной вами "
            "папки набор не меняет: в ней могут быть данные других программ. Если "
            "папка только для набора, выполните: chmod 700 {path}. Иначе укажите в "
            "PYCOURSE_HOME другую папку или уберите эту переменную, и набор возьмёт "
            "папку по умолчанию."
        ),
        "en": (
            "The settings folder {path} from PYCOURSE_HOME can be read or entered by "
            "other users, so the kit does not use it. The kit does not change the "
            "mode of a folder you chose: it may hold data of other programs. If the "
            "folder is only for the kit, run: chmod 700 {path}. Otherwise set "
            "PYCOURSE_HOME to another folder, or unset it to use the default one."
        ),
        "fi": (
            "Muut käyttäjät voivat lukea tai avata PYCOURSE_HOME-muuttujan "
            "asetuskansion {path}, joten paketti ei käytä sitä. Paketti ei muuta "
            "itse valitsemasi kansion oikeuksia: siinä voi olla muiden ohjelmien "
            "tietoja. Jos kansio on vain paketille, aja: chmod 700 {path}. Muuten "
            "aseta PYCOURSE_HOME toiseen kansioon tai poista muuttuja, jolloin "
            "paketti käyttää oletuskansiota."
        ),
    },
    "security.home-unreadable": {
        "ru": (
            "Набор не может открыть папку настроек {path}, поэтому не использует её. "
            "Папка должна принадлежать вам и быть открыта только вам. "
            "Выполните: chmod 700 {path}"
        ),
        "en": (
            "The kit cannot open the settings folder {path}, so it does not use it. "
            "The folder must be yours and open to you only. Run: chmod 700 {path}"
        ),
        "fi": (
            "Paketti ei voi avata asetuskansiota {path}, joten se ei käytä sitä. "
            "Kansion on oltava sinun ja vain sinun avattavissasi. "
            "Aja: chmod 700 {path}"
        ),
    },
    "security.key-tightened": {
        "ru": (
            "Файл ключа {path} был открыт другим пользователям. "
            "Набор сделал его закрытым (chmod 600)."
        ),
        "en": (
            "The key file {path} was open to other users. "
            "The kit made it private (chmod 600)."
        ),
        "fi": (
            "Avaintiedosto {path} oli muiden käyttäjien saatavilla. "
            "Paketti teki siitä yksityisen (chmod 600)."
        ),
    },
    "security.key-tighten-failed": {
        "ru": (
            "Файл ключа {path} открыт другим пользователям, и набор не смог это "
            "исправить, поэтому ключ не используется. Выполните: chmod 600 {path} "
            "или отзовите ключ в профиле на сайте и привяжите компьютер заново."
        ),
        "en": (
            "The key file {path} is open to other users and the kit could not fix "
            "that, so the key is not used. Run: chmod 600 {path} or revoke the key "
            "in your profile on the site and link this computer again."
        ),
        "fi": (
            "Avaintiedosto {path} on muiden käyttäjien saatavilla, eikä paketti "
            "voinut korjata sitä, joten avainta ei käytetä. Aja: chmod 600 {path} "
            "tai peru avain sivuston profiilissa ja yhdistä tämä kone uudelleen."
        ),
    },
    # Doctor: where the kit keeps its own files.
    "doctor.settings-dir": {
        "ru": "папка настроек набора: {path}",
        "en": "kit settings folder: {path}",
        "fi": "paketin asetuskansio: {path}",
    },
    "doctor.settings-not-writable": {
        "ru": (
            "набор не может писать в папку настроек {path} или создать её там: "
            "проверьте права на эту папку (или на папку над ней) либо укажите "
            "другую папку в PYCOURSE_HOME"
        ),
        "en": (
            "the kit cannot write to the settings folder {path} or create it there: "
            "check the permissions of this folder (or the folder above it), or set "
            "PYCOURSE_HOME to another folder"
        ),
        "fi": (
            "paketti ei voi kirjoittaa asetuskansioon {path} eikä luoda sitä sinne: "
            "tarkista tämän kansion (tai sen yläkansion) oikeudet tai aseta "
            "PYCOURSE_HOME-muuttujaan toinen kansio"
        ),
    },
    "doctor.settings-files": {
        "ru": "файлы набора в ней: {files}",
        "en": "kit files in it: {files}",
        "fi": "paketin tiedostot siinä: {files}",
    },
    "doctor.settings-none": {
        "ru": "файлов набора в ней пока нет",
        "en": "no kit files in it yet",
        "fi": "siinä ei ole vielä paketin tiedostoja",
    },
    # Tutor view.
    "help.tutor": {
        "ru": "краткий JSON для тьютора: язык, пройденные упражнения, подсказки",
        "en": "short JSON for the tutor: language, passed exercises, hints",
        "fi": "lyhyt JSON tutorille: kieli, läpäistyt tehtävät, vihjeet",
    },
    "tutor.home-tightened": {
        "ru": (
            "Папка настроек набора была открыта для чтения другим пользователям. "
            "Набор сделал её закрытой (chmod 700)."
        ),
        "en": (
            "The kit settings folder was readable by other users. "
            "The kit made it private (chmod 700)."
        ),
        "fi": (
            "Muut käyttäjät pystyivät lukemaan paketin asetuskansiota. "
            "Paketti teki siitä yksityisen (chmod 700)."
        ),
    },
    "tutor.settings-problem": {
        "ru": (
            "Набор не может безопасно использовать папку настроек набора или файл "
            "состояния в ней. Чтобы узнать, что не так и как это исправить, "
            "выполните в своём терминале: uv run pycourse status"
        ),
        "en": (
            "The kit cannot safely use the kit settings folder or the state file in "
            "it. To see what is wrong and how to fix it, run in your own terminal: "
            "uv run pycourse status"
        ),
        "fi": (
            "Paketti ei voi turvallisesti käyttää paketin asetuskansiota tai siinä "
            "olevaa tilatiedostoa. Näet vian ja korjausohjeen, kun ajat omassa "
            "päätteessäsi: uv run pycourse status"
        ),
    },
    "hint.no-consent": {
        "ru": (
            "Согласия на работу с тьютором для текущей учётной записи нет, поэтому "
            "подсказка тьютора не записана. Выполните: uv run pycourse tutor-consent"
        ),
        "en": (
            "There is no tutor consent for the current account, so the tutor's hint "
            "was not recorded. Run: uv run pycourse tutor-consent"
        ),
        "fi": (
            "Nykyiselle tilille ei ole tutorin suostumusta, joten tutorin vihjettä "
            "ei kirjattu. Aja: uv run pycourse tutor-consent"
        ),
    },
    "tutor.view-no-consent": {
        "ru": (
            "Согласия на работу с тьютором для этой учётной записи нет, поэтому "
            "данные для тьютора не показаны. Выполните: uv run pycourse tutor-consent"
        ),
        "en": (
            "There is no tutor consent for this account, so the tutor view is not "
            "shown. Run: uv run pycourse tutor-consent"
        ),
        "fi": (
            "Tälle tilille ei ole tutorin suostumusta, joten tutorin näkymää ei "
            "näytetä. Aja: uv run pycourse tutor-consent"
        ),
    },
}


# A missing parameter raises KeyError, so a forgotten value never reaches the learner
# as a raw "{name}" placeholder.
def t(key: str, locale: Locale, **params: str | int) -> str:
    return MESSAGES[key][locale].format_map(params)
