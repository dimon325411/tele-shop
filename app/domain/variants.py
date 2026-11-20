"""Product variant detection for resellers.

Prices are comparable only within the same configuration: an iPhone 15 Pro 128 GB and 512 GB are
different markets. ``variant_of`` extracts the storage size from the title; ``is_junk`` flags listings
that are not a working device (damaged, parts, locked, accessories) so they never pollute the median
or show up as a "deal".
"""

from __future__ import annotations

import re

from app.domain.text import normalize

_STORAGE = re.compile(r"\b(32|64|128|256|512)\s*gb\b|\b(1|2)\s*tb\b")

# anywhere in the title: damaged / locked / not a sale of a device
JUNK_WORDS = [
    "uszkodzony", "uszkodzona", "uszkodzone", "pekniety", "peknieta", "pekniete", "zbity", "zbita",
    "nie dziala", "niedzialajacy", "na czesci", "do naprawy", "zalany", "zalana", "bootloop", "wadliwy",
    "icloud", "blokada", "zablokowany", "zablokowana", "simlock",
    "zamienie", "zamiana", "kupie", "skupuje", "skup", "atrapa", "makieta",
    "zarezerwowane", "zarezerwowany", "zarezerwowana", "rezerwacja", "sprzedane", "sprzedany", "sprzedana",
    # a streaming handheld, not a console ("PlayStation Portal do PS5")
    "playstation portal", "stacja ladujaca", "stacja dokujaca", "ps portal", "ps5 portal",
]
# several different models in one title ("iPhone 15 Pro Max iPhone 16 Pro ...") = a shop list, not one device
_MODEL_NUMBER = re.compile(r"\b(?:iphone|rtx|gtx|rx)\s*(\d{2,4})")
# only when the title STARTS with them ("Etui do iPhone 15 Pro"), since good offers often
# list extras ("iPhone 15 Pro + etui + pudelko")
ACCESSORY_PREFIXES = ["etui", "case", "szklo", "szybka", "folia", "obudowa", "ladowarka", "kabel", "pudelko",
                      "plecki", "wyswietlacz", "bateria", "pasek", "uchwyt", "korpus", "klapka", "czesci",
                      # consoles: a pad, a game or a stand sold alone ("Pad do PS5", "Gra FIFA 25 PS5")
                      "pad", "pady", "kontroler", "kontrolery", "dualsense", "dualshock", "gra", "gry",
                      "podstawka", "stojak",  "naped", "sluchawki", "kamera", "naklejka", "naklejki",
                      "skin", "oslona", "wentylator", "chlodzenie", "dysk", "zasilacz"]
_JUNK = [w.split() for w in JUNK_WORDS]


_CONSOLE = re.compile(r"\b(?:ps5|playstation\s*5|xbox)\b")
_DIGITAL = re.compile(r"\bdigit\w*|\bbez\s+(?:napedu|czytnika|plyt)\b|\bwersja\s+cyfrowa\b")


def console_variant(text: str) -> str | None:
    """Console model and edition: PS5 / PS5 Pro, with or without a disc drive, Xbox Series X/S.

    An edition that the title does not mention counts as the disc version (sellers of the Digital
    Edition almost always say so)."""
    if re.search(r"\b(?:ps5|playstation\s*5)\b|\bcfi\s*\d{4}", text):
        if re.search(r"\b(?:ps5|playstation\s*5)\s*pro\b|\bcfi\s*7\d{3}", text):
            return "ps5pro"
        # Slim and Fat are one market on OLX (live data: ~20 working PS5 at a time, splitting by
        # generation left every group below the 5 prices a median needs); disc vs digital and Pro differ.
        edition = "digital" if _DIGITAL.search(text) else "disc"
        return f"ps5_{edition}"
    if re.search(r"\bxbox\b", text):
        if re.search(r"\bseri(?:es|a|e)\s*x\b|\bxsx\b", text):
            return "xsx_digital" if _DIGITAL.search(text) else "xsx"
        if re.search(r"\bseri(?:es|a|e)\s*s\b|\bxss\b", text):
            return "xss_1tb" if re.search(r"\b1\s*tb\b", text) else "xss_512gb"
    return None


def variant_of(title: str | None, category: str | None = None) -> str | None:
    """A configuration key, with RAM, storage and VRAM kept in separate dimensions."""
    text = normalize(title)
    if category == "konsole" or (category is None and _CONSOLE.search(text)):
        return console_variant(text)
    laptop = category == 'laptopy' or 'macbook' in text or 'laptop' in text
    desktop = category == 'komputery' or bool(re.search(r'\b(?:komputer|pc|zestaw)\b', text))
    gpu = category == 'karty_graficzne' or bool(re.search(r'\b(?:rtx|gtx|rx)\s*\d', text))
    if laptop or desktop:
        ram = re.search(r'\b(4|8|16|18|24|32|36|48|64|96|128)\s*gb\s*(?:ram|ddr\d?)\b', text)
        if ram is None:
            ram = re.search(r'\b(?:ram|ddr\d?)\s*(4|8|16|24|32|48|64|96|128)\s*gb\b', text)
        if ram is None and laptop:
            ram = re.search(r'\b(8|16|18|24|32|36|48|64|96|128)\s*(?:gb\s*)?(?:ram\w*|unified)\b', text)
        compact = re.search(r'\b(4|8|16|18|24|32|36|48|64|96|128)\s*(?:gb)?\s*/\s*(128|256|512|1024|2048|[124]\s*tb)\b',
                            (title or '').lower()) if laptop else None
        if compact is None and laptop and ram is None:
            # "MacBook Air M1 8GB 256GB", "16 GB / 512 GB SSD", "8gb 256 ssd": RAM first, then storage
            pair = re.search(r'\b(4|8|16|18|24|32|36|48|64|96)\s*gb\s*(?:/|\+|,|-)?\s*'
                             r'(?:(128|256|512)\s*(?:gb|ssd)\b|(1|2|4)\s*tb\b)', text)
            if pair:
                ram_size = pair.group(1)
                storage = f'{pair.group(2)}gb' if pair.group(2) else f'{pair.group(3)}tb'
                model = product_model(title)
                if 'macbook' in text and model is None:
                    return None
                prefix = (model + '_') if model else ''
                if not prefix and not desktop:
                    return None
                if not desktop:
                    return f'{prefix}ram{ram_size}gb_ssd{storage}'
        disks = [m for m in _STORAGE.finditer(text) if ram is None or not (ram.start() <= m.start() < ram.end())]
        disk = disks[0] if disks else None
        if compact:
            ram_size = compact.group(1)
            raw = compact.group(2).replace(' ', '')
            size = int(raw[:-2]) * 1024 if raw.endswith('tb') else int(raw)
            storage = f'{size // 1024}tb' if size >= 1024 else f'{size}gb'
        elif ram is not None and disk is not None:
            ram_size = ram.group(1)
            storage = f'{disk.group(1)}gb' if disk.group(1) else f'{disk.group(2)}tb'
        elif laptop and disk is not None and 'macbook' in text and product_model(title):
            # Only storage in the title ("MacBook Air M2 256GB"): a separate "RAM not stated" group
            storage = f'{disk.group(1)}gb' if disk.group(1) else f'{disk.group(2)}tb'
            return f'{product_model(title)}_ramnn_ssd{storage}'
        else:
            return None
        cpu = re.search(r'\b(i[3579])\s*(\d{4,5}[a-z]*)\b|\bryzen\s*([3579])\s*(\d{4}[a-z]*)\b', text)
        if desktop and cpu is None:
            return None
        model = product_model(title)
        if desktop:
            graphics = re.search(r'\b(?:rtx|gtx|rx)\s*\d{3,4}(?:\s*(?:ti super|ti|super|xtx|xt))?\b', text)
            if graphics is None:
                return None
            memory = re.search(r'\b(4|6|8|10|11|12|16|20|24|32|48)\s*g(?:b)?\b', text[graphics.end():])
            if memory is None or (ram and ram.start() <= graphics.end() + memory.start() < ram.end()):
                return None
            gpu_key = graphics.group().replace(' ', '') + 'vram' + memory.group(1) + 'gb'
            cpu_key = (cpu.group(1) + cpu.group(2)) if cpu.group(1) else ('ryzen' + cpu.group(3) + cpu.group(4))
            prefix = cpu_key + '_' + gpu_key + '_'
        else:
            if model is None:
                return None
            prefix = model + '_'
        # Do not label an unspecified disk (or an HDD) as SSD.
        disk_type = 'ssd' if laptop or 'ssd' in text else ('hdd' if 'hdd' in text else 'disk')
        return f'{prefix}ram{ram_size}gb_{disk_type}{storage}'
    if gpu:
        m = re.search(r'\b(4|6|8|10|11|12|16|20|24|32|48)\s*g(?:b)?\b', text)
        model = product_model(title)
        return f'{model}_vram{m.group(1)}gb' if m and model else None
    m = _STORAGE.search(text)
    if not m:
        return None
    return f"{m.group(1)}gb" if m.group(1) else f"{m.group(2)}tb"


def product_model(title: str | None) -> str | None:
    text = normalize(title)
    patterns = [r'\biphone\s+(?:air|\d{1,2}[a-z]?(?:\s+(?:pro max|pro|plus))?)\b',
                r'\bmacbook\s+(?:air|pro)\s+m\d(?:\s+(?:pro|max|ultra))?\b',
                r'\b(?:rtx|gtx|rx)\s*\d{3,4}(?:\s*(?:ti super|ti|super|xtx|xt))?\b']
    if 'macbook' in text:
        # "MacBook Pro 14 M1 Pro", "Macbook Air 2022 M2", "M1 Max 32gb 1tb Apple MacBook Pro 16"
        kind = re.search(r'\bmacbook\s+(air|pro)\b', text)
        chip = re.search(r'\bm\s?([1-5])(?:\s+(pro|max|ultra))?\b', text)
        if chip:
            line = kind.group(1) if kind else ('pro' if chip.group(2) else None)
            if line:
                return 'macbook' + line + 'm' + chip.group(1) + (chip.group(2) or '')
        return None
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group().replace(' ', '')
    return None


def listing_variant(listing) -> str | None:
    return variant_of(listing.title, listing.category)


def needs_configuration(listing) -> bool:
    text = normalize(listing.title)
    return listing.category in {'iphone', 'laptopy', 'komputery', 'karty_graficzne'} or bool(
        re.search(r'\b(?:iphone|macbook|laptop|komputer|pc|rtx|gtx|rx)\b', text))


def has_description_defect(description: str | None) -> bool:
    """Conservative affirmative defect signals; negated claims are not defects."""
    text = normalize(description)
    text = re.sub(r'\b(?:bez|brak)\s+(?:blokady?|icloud|uszkodzen|wad)\b(?:\s+icloud)?', '', text)
    text = re.sub(r'\b(?:nie jest|nie byl)\s+(?:uszkodzony|zalany)\b', '', text)
    return bool(re.search(r'\b(?:uszkodzon[aye]|uszkodzony|nie dziala|na czesci|do naprawy|'
                          r'blokada icloud|zablokowany|zalany|zbity ekran)\b', text))


# Console category is full of games and older platforms; they are not a console and must not set its price.
_PLATFORM = re.compile(r"\b(?:ps\s*\d|psx|psp|psone|playstation|xbox|nintendo|switch)\b")
_OLD_PLATFORM = re.compile(r"\b(?:ps\s*[1-4]|psx|psp|psone|ps\s*vita|playstation\s*[1-4]|xbox\s*(?:one|360))\b")
_GAMES = re.compile(r"\b(?:gry|gier|gra|games?|steelbook|kolekcjonerska|collectors?|kollectors|deluxe|limited|"
                    r"special edition|goty|pudelkowa|pudelkowe|wydanie|wydania|series x s)\b")
# "konsola" as the item, not "gry na konsolę"
_KONSOLA = re.compile(r"(?<!na )(?<!do )\bkonsol[aeiy]\b")


_CONSOLE_BUNDLE = re.compile(r"^(?:gry|gra)\s+(?:i|\+)\s+konsol[aeiy]\b.*\b(?:ps5|playstation\s*5|series)\b")


def is_console_junk(title: str | None) -> bool:
    """Games, collector's editions and PS4/Xbox One items listed among consoles."""
    text = normalize(title)
    if not _PLATFORM.search(text) or re.search(r"\b(?:komputer|pc|laptop|rtx|gtx|iphone|macbook)\b", text):
        return False
    tokens = text.split()
    games_first = bool(tokens) and tokens[0] in {"gry", "gra", "gier", "games", "game", "sprzedam"} and \
        bool(_GAMES.search(" ".join(tokens[:3])))
    if games_first and not _CONSOLE_BUNDLE.search(text):
        return True  # "Gry na PS5", but "Gry i konsola Xbox Series S" is a console bundle
    console = bool(_KONSOLA.search(text))
    if _OLD_PLATFORM.search(text) and not console:
        return True
    return bool(_GAMES.search(text)) and not console and "+" not in (title or "")


def is_junk(title: str | None) -> bool:
    """True for damaged/locked devices, parts, accessories, swap or "will buy" posts (title only)."""
    tokens = normalize(title).split() if title else []
    if not tokens:
        return False
    bundle = _CONSOLE_BUNDLE.search(" ".join(tokens))
    if (tokens[0] in ACCESSORY_PREFIXES and not bundle) or (tokens[0] in {"nowe", "nowy", "nowa", "oryginalne", "oryginalny"}
                                           and len(tokens) > 1 and tokens[1] in ACCESSORY_PREFIXES):
        return True
    for words in _JUNK:
        n = len(words)
        for i in range(len(tokens) - n + 1):
            if tokens[i:i + n] == words:
                return True
    if is_console_junk(title):
        return True
    return len(set(_MODEL_NUMBER.findall(" ".join(tokens)))) > 1
