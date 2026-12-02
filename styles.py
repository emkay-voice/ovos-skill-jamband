"""The band's styles: what each part plays, a bar at a time.

A part's bar is a list of notes ["note", beat, channel, pitch, velocity,
beats]; the jam turns beats into seconds and sends them. Each style has its
groove for every part, so "add the bass" in a swing gets a walking bass, in
reggae a one-drop bass, in disco octaves.

Parts: drums, bass, piano, guitar, organ, strings, brass, sax, bandoneon.

The styles themselves are data: styles/<name>.json - tempo, key, chords,
the time (`beats_per_bar`: 4, 3 for a waltz, 2 for a polka), the band in the
order it comes in, General MIDI programs, the drum pattern, the bass's kind
and the comping rhythm of each part, who plays the melody and who solos,
and the style's name in every language (`say`). A new file is a new style
(its name is the file's; add the words for it to each locale's <name>.voc).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .music import NAMES, Chord, Key, note_in, voicing

CHANNEL = {"drums": 9, "bass": 1, "piano": 2, "guitar": 3, "strings": 4, "brass": 5,
           "organ": 6, "sax": 7, "bandoneon": 8}
PARTS = list(CHANNEL)

# General MIDI drum keys
KICK, RIM, SNARE, CLAP, HAT, PEDAL, OPEN, CRASH, RIDE, TOM = 36, 37, 38, 39, 42, 44, 46, 49, 51, 45


@dataclass
class Style:
    name: str
    tempo: int
    key: Key
    progression: list[str]          # degrees, a bar each
    programs: dict                  # part -> GM program
    band: list[str]                 # "the whole band": the parts in the order they come in
    swing: bool = False
    drums: list = field(default_factory=list)    # [(beat, key, velocity, bar)] a bar; bar: every (None), even (0) or odd (1)
    bass: str = "roots"
    comp: dict = field(default_factory=dict)     # part -> [(beat, beats)] chord hits
    meter: int = 4                               # beats a bar: 4, 3 (a waltz) or 2 (a polka)
    fills: bool = True                           # a drum fill and a crash at the end of each round
    lead: str = "piano"                          # who plays a melody
    soloists: list = field(default_factory=lambda: ["piano"])   # who solos ("a solo": the first)
    scale: str = "major"                         # what a solo is made of (solo.SCALES)
    say: dict = field(default_factory=dict)      # its name, per language ("en", "da", ...)

    def title(self, lang: str = "en") -> str:
        """The style's name to say in `lang` ("Viennese waltz", "wienervals")."""
        code = (lang or "en").split("-")[0].lower()
        return self.say.get(lang) or self.say.get(code) or self.say.get("en") or self.name.replace("_", " ")


#: drums by name, as the style files write them
DRUMS = {"kick": KICK, "rim": RIM, "snare": SNARE, "clap": CLAP, "hat": HAT, "pedal": PEDAL, "open": OPEN,
         "crash": CRASH, "ride": RIDE, "tom": TOM,
         # the latin percussion
         "bongo": 60, "bongo_low": 61, "conga_slap": 62, "conga": 63, "conga_low": 64, "timbale": 65,
         "timbale_low": 66, "cowbell": 56, "maracas": 70, "guiro": 73, "guiro_long": 74, "clave": 75,
         "tambourine": 54, "triangle": 81}
#: how a bass can walk (bar_notes below plays each)
BASSES = ("walking", "boogie", "eighths", "octaves", "funk", "onedrop", "bossa", "tango", "march", "roots",
          "waltz", "polka", "chacha", "tumbao", "rumba", "twostep", "quadrille")
METERS = (2, 3, 4)
STYLE_DIR = Path(__file__).resolve().parent / "styles"


def parse_key(text: str) -> Key:
    """"F", "Em", "C#m", "Bb" -> a Key."""
    minor = text.endswith("m")
    name = text[:-1] if minor else text
    return Key(NAMES.index(name) if name in NAMES else NAMES.index(FLATS.get(name, name)), minor)


FLATS = {"Db": "C#", "D#": "Eb", "Gb": "F#", "G#": "Ab", "A#": "Bb"}


def _drum(entry) -> tuple:
    """["ride", beat, velocity] or ["clave", beat, velocity, bar] (bar 0 or 1: every other bar)."""
    k, b, v = entry[:3]
    every = int(entry[3]) if len(entry) > 3 else None
    return float(b), DRUMS[k] if isinstance(k, str) else int(k), int(v), every


def load_style(path: Path) -> Style:
    """A style from its JSON file (styles/<name>.json)."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    band = list(d["band"])
    soloists = list(d.get("soloists") or [p for p in band if p not in ("drums", "bass")][:1] or ["piano"])
    return Style(
        name=Path(path).stem, tempo=int(d["tempo"]), key=parse_key(d["key"]), progression=list(d["progression"]),
        programs={k: int(v) for k, v in d["programs"].items()}, band=band, swing=bool(d.get("swing")),
        drums=[_drum(e) for e in d.get("drums", [])],
        bass=d.get("bass", "roots"), comp={p: [(float(b), float(n)) for b, n in hits] for p, hits in d.get("comp", {}).items()},
        meter=int(d.get("beats_per_bar", 4)), fills=bool(d.get("fills", True)),
        lead=d.get("lead") or soloists[0], soloists=soloists, scale=d.get("scale", "major"), say=dict(d.get("say") or {}))


def load_styles(folder: Path = STYLE_DIR) -> dict:
    return {p.stem: load_style(p) for p in sorted(Path(folder).glob("*.json"))}


STYLES = load_styles()
DEFAULT = "swing"


def _swing(beat: float) -> float:
    """Shuffle: an off-beat eighth comes a triplet later."""
    return beat + 1 / 6 if abs(beat % 1 - 0.5) < 1e-6 else beat


@dataclass
class BarContext:
    chord: Chord
    next_chord: Chord
    key: Key
    bar: int                 # bars since the jam began
    last_of_phrase: bool     # the last bar of the progression (a fill goes here)
    entering: set            # parts that come in on this bar
    memory: dict             # per part, from bar to bar (voicings)


def bar_notes(style: Style, part: str, ctx: BarContext) -> list:
    """One bar of `part` in `style`: ["note", beat, channel, pitch, velocity, beats]."""
    ch = CHANNEL[part]
    out = []
    m = style.meter
    last = m - 1                      # the last beat of the bar

    def note(beat, pitch, vel, beats):
        if 0 <= pitch < 128:
            out.append(["note", beat, ch, int(pitch), int(max(1, min(127, vel))), beats])

    c, nxt = ctx.chord, ctx.next_chord
    if part == "drums":
        fill = ctx.last_of_phrase and style.fills
        for beat, key, vel, every in style.drums:
            if every is not None and ctx.bar % 2 != every:
                continue
            if fill and beat >= last and key in (SNARE, RIM, CLAP):
                continue
            note(beat, key, vel, 0.2)
        if fill:                                     # a fill into the next round
            for k in range(4):
                note(last + k / 4, SNARE if k % 2 == 0 else TOM, 74 + 10 * k, 0.15)
        if (style.fills and ctx.bar % len(style.progression) == 0 and ctx.bar > 0) or "drums" in ctx.entering:
            note(0, CRASH, 104, 1.5)
    elif part == "bass":
        r = note_in(c.root, 33)
        third = r + (3 if c.minor else 4)
        fifth = r + 7
        low_fifth = fifth - 12 if fifth > 45 else fifth
        seventh = r + (10 if c.quality in ("7", "m7", "min") else 11)
        n = note_in(nxt.root, 33)
        approach = n - 1 if n - 1 != fifth else n + 1
        kind = style.bass
        if kind == "walking":
            line = [r, third, fifth, approach] if ctx.bar % 2 == 0 else [r, r + 2, third, approach]
            for k, p in enumerate(line):
                note(k, p, 96 if k % 2 == 0 else 84, 0.9)
        elif kind == "boogie":
            for k, p in enumerate([r, third, fifth, r + 9, seventh, r + 9, fifth, third]):
                note(k / 2, p, 100 if k % 2 == 0 else 82, 0.42)
        elif kind == "eighths":
            for k in range(8):
                note(k / 2, r + (12 if k == 7 else 0), 100 if k % 2 == 0 else 86, 0.42)
        elif kind == "octaves":
            for k in range(8):
                note(k / 2, r + (12 if k % 2 else 0), 104 if k % 2 == 0 else 90, 0.4)
        elif kind == "funk":
            for beat, p, vel in ((0, r, 112), (0.75, r + 12, 90), (1.5, seventh, 92), (2.5, r, 108),
                                 (2.75, r, 80), (3.25, fifth, 94), (3.5, r + 12, 88)):
                note(beat, p, vel, 0.22)
        elif kind == "onedrop":
            for beat, p, d in ((0, r, 0.9), (1.5, fifth, 0.4), (2.0, fifth, 0.4), (2.5, r + 12, 0.4), (3.5, third, 0.4)):
                note(beat, p, 104, d)
        elif kind == "bossa":
            for beat, p, d in ((0, r, 1.4), (1.5, low_fifth, 0.45), (2, low_fifth, 1.4), (3.5, r, 0.45)):
                note(beat, p, 92, d)
        elif kind in ("march", "twostep"):
            # the left hand of the old gymnastics pianist on the radio: oom on 1 and 3
            # (in a two-step the bass alternates root and fifth, and walks up to the next chord)
            note(0, r, 100, 0.9)
            note(2, low_fifth if kind == "march" or ctx.bar % 2 == 0 else third - 12 if third > 45 else third, 92, 0.9)
            if ctx.last_of_phrase or (kind == "twostep" and c.root != nxt.root):
                note(3, approach, 84, 0.45)                # a little run up into the next chord
                note(3.5, approach + (1 if approach < n else -1), 84, 0.45)
        elif kind == "tango":
            for beat, p, vel in ((0, r, 108), (1, r, 82), (2, fifth, 100), (3, r, 82)):
                note(beat, p, vel, 0.42)
            note(1.75, r + 6, 70, 0.2)                     # the drag into 3
        elif kind == "waltz":
            # the "oom" of oom-pah-pah: the root, the fifth on every other bar
            note(0, r if ctx.bar % 2 == 0 or ctx.last_of_phrase else low_fifth, 100, 0.9)
        elif kind == "polka":
            # 2/4: the tuba on 1, the fifth on 2 - a little run into the next round
            if ctx.last_of_phrase:
                note(0, r, 104, 0.45)
                note(1, approach, 88, 0.45)
                note(1.5, approach + (1 if approach < n else -1), 88, 0.45)
            else:
                note(0, r, 104, 0.45)
                note(1, low_fifth, 92, 0.45)
        elif kind == "quadrille":
            # 2/4, lighter than a polka: root and fifth, the third on the way back
            note(0, r, 92, 0.8)
            note(1, low_fifth if ctx.bar % 2 == 0 else third, 82, 0.8)
        elif kind == "chacha":
            # 1 and 3 - and the "cha-cha" on 4-and, into the next 1
            for beat, p, vel, d in ((0, r, 104, 1.4), (2, low_fifth, 92, 0.9), (3, r, 96, 0.4), (3.5, r, 96, 0.4)):
                note(beat, p, vel, d)
        elif kind == "tumbao":
            # salsa: nothing on 1 - the "and" of 2, and 4 already the next chord's root
            note(1.5, low_fifth, 100, 1.4)
            note(3, n, 104, 1.0)
        elif kind == "rumba":
            for beat, p, vel, d in ((0, r, 100, 1.4), (1.5, third, 84, 0.45), (2, low_fifth, 92, 0.9),
                                    (3, r + 12 if ctx.bar % 2 else approach, 84, 0.9)):
                note(beat, p, vel, d)
        else:
            note(0, r, 100, 1.9)
            if m >= 3:
                note(m // 2 if m == 4 else 2, r, 92, 0.9 if m == 3 else 1.9)
    elif part in ("piano", "guitar", "organ", "bandoneon"):
        low = {"piano": 57, "guitar": 52, "organ": 55, "bandoneon": 57}[part]
        v = voicing(c, low, ctx.memory.get(part))
        ctx.memory[part] = v
        if part == "guitar" and style.name == "rock":
            v = [note_in(c.root, 40), note_in(c.root, 40) + 7, note_in(c.root, 40) + 12]    # power chord
        hits = style.comp.get(part, [(0, m - 0.1)])
        if style.name == "tango" and part == "bandoneon" and ctx.bar % 2 == 1:
            hits = [(0, 0.45), (1.5, 0.45), (3, 0.45)]                            # sincopa: 3-3-2
        strong = (0, 2) if m == 4 else (0,)
        for k, (beat, beats) in enumerate(hits):
            vel = (96 if beat in strong else 80) if part != "organ" else 60
            for p in v:
                note(beat, p, vel - (6 if part == "guitar" else 0), beats)
    elif part == "strings":
        for p in voicing(c, 62, ctx.memory.get(part)):
            note(0, p, 52 if ctx.bar % 4 else 60, m - 0.05)
        ctx.memory[part] = voicing(c, 62, ctx.memory.get(part))
    elif part == "sax":
        tones = c.tones()
        line = [note_in(tones[1], 60), note_in(tones[-1], 60)]            # the third, then the seventh
        if style.swing and m == 4:
            note(0, line[0], 70, 1.9)
            note(2, line[1], 66, 1.9)
        else:
            note(0, line[0], 64, m - 0.1)
    elif part == "brass":
        v = voicing(c, 62)
        if ctx.bar % 2 == 1 or "brass" in ctx.entering:
            hits = {4: [(2.5, 0.3), (3.5, 0.3)], 3: [(1, 0.3), (2, 0.3)], 2: [(1.5, 0.3)]}[m]
            if "brass" in ctx.entering:
                hits = [(0, 0.6)]
            elif style.name in ("funk", "disco"):
                hits = [(1.5, 0.2), (3.5, 0.2)]
            for beat, beats in hits:
                for p in v + [v[0] + 12]:
                    note(beat, p, 108 if beat == 0 else 92, beats)
    if style.swing:
        for e in out:
            e[1] = _swing(e[1])
    # nothing begins after the bar line; nothing a groove plays rings into the next bar
    return [e[:5] + [min(e[5], m - e[1])] for e in out if e[1] < m - 1e-9]


def programs(style: Style) -> list:
    """The program changes for every part's channel."""
    return [["program", 0, CHANNEL[p], style.programs[p]] for p in PARTS if p != "drums" and p in style.programs]
