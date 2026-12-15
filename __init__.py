"""ovos-skill-jamband: a band you lead with your voice.

  "let's jam"                 "What do we start with? Drums?"
  "drums"                     the drums start - "Yeah! That's good."
  "and a bass"                the bass comes in on the next bar
  "the whole band"            "And now... the whole orchestra!"
  "faster" / "slower"         "make it reggae"   "in G minor"
  "a sax solo"  "a break"     "from the top"     "an intro"
  "here's my melody"          hum it, play it on a MIDI keyboard - or say
                              it: "the notes are C D E C" - and the band
                              plays it, with chords that suit it
  "a reggae over Frère Jacques"  a tune everybody knows (tunes.py: free
                              ones - folk songs, nursery rhymes, the classics)
  "let's finish"              a big last chord - "Shall I save that jam?"

  "surprise me"               Emkay's own jam: a tune, a style, an intro,
                              solos, a break, the ending - interrupt it to
                              change it, save it after

  "help me make a jam"        Emkay asks: which style, which key, and
                              brings the band in one by one
  "play my jam Friday blues"  a saved jam, played as it was - say anything
                              and it is yours to change
  "what jams do I have?"      yours, and the ones that come with the skill

Styles: swing, blues, rock, pop, funk, disco, reggae, bossa, tango, march,
and for dancing waltz, Viennese waltz, polka, cha-cha, salsa, rumba, country
and quadrille (the waltzes in 3/4, polka and quadrille in 2/4) - each with
its own groove for every part, in any key. The band is
ovos-phal-plugin-midi, the device's MIDI instrument: the jam sends it a
bar ahead, so a change is heard on the next bar line and the music never
stops. While the jam plays, what you say goes to it first (no wake word
needed after Emkay answers: it listens again).

The pieces: music.py (keys, chords), styles.py (what each part plays),
solo.py (improvising), melody.py (your melody: said, played or hummed, and
its chords), tunes.py (the library), compose.py (Emkay's own jams), listen.py (the microphone and the keyboard), jam.py (a bar
ahead to the plugin, and the log that saves it), jams.py (saved jams and
MIDI files), words.py (what a sentence asks for), screen.py (the screen).
"""
from __future__ import annotations

import random
import threading
import time
from pathlib import Path

from ovos_bus_client.message import Message
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills import OVOSSkill

try:   # ovos-workshop 8: converse is ConversationalSkill's
    from ovos_workshop.skills.converse import ConversationalSkill
except ImportError:  # before it, every OVOSSkill could converse
    ConversationalSkill = OVOSSkill

from .asking import Asking
from . import melody as M
from . import screen
from . import tunes as T
from .compose import LEADS, chords_for, chords_of, compose
from .jam import LEAD_CHANNEL, Jam, State, encode_change
from .jams import Jams
from .listen import Listen
from .styles import CHANNEL, DEFAULT, PARTS, STYLES
from .words import Words

SKILL_ROOT = Path(__file__).resolve().parent
MIDI_WAIT = 3.0             # seconds to wait for the MIDI plugin to answer
KEEP_ACTIVE_BARS = 8        # say so to OVOS every this many bars: what you say goes to the jam first
ANSWER_WAIT = 25.0          # a question Emkay asked waits this long for its answer
SAVE_AFTER_BARS = 8         # a jam this long is worth offering to save
BACKGROUND_VOLUME = 0.45    # background music for another skill: this loud (0-1), unless it asks otherwise


class JamBandSkill(Asking, ConversationalSkill):

    def __init__(self, *args, **kwargs):
        # before OVOSSkill's own setup: its intents can be asked before initialize() has run
        self.jam: Jam | None = None
        self._words: dict = {}
        self._lock = threading.RLock()
        self.asking: dict | None = None        # a question Emkay asked: {"what", "until", ...}
        self.background: dict | None = None    # music under another skill: {"jam", "for"}
        self.playing_name = ""                  # the saved (or Emkay's own) jam being played: the screen's title
        self.offer_save = True                  # at the end: "Shall I save it?" (not for a saved jam as it was)
        self.guided = False
        self.listening = False                  # hearing your melody
        super().__init__(*args, **kwargs)

    def initialize(self):
        # the control panel's Jamband page (panel/), over the message bus
        for msg_type, handler in (("ovos.jamband.jams.list", self.handle_panel_list),
                                  ("ovos.jamband.jams.rename", self.handle_panel_rename),
                                  ("ovos.jamband.jams.delete", self.handle_panel_delete),
                                  ("ovos.jamband.jams.midi", self.handle_panel_midi),
                                  ("ovos.jamband.jams.play", self.handle_panel_play),
                                  ("ovos.jamband.stop", self.handle_panel_stop),
                                  # background music for other skills (a workout, a game, ...)
                                  ("ovos.jamband.background.start", self.handle_background_start),
                                  ("ovos.jamband.background.stop", self.handle_background_stop),
                                  ("ovos.jamband.background.status", self.handle_background_status),
                                  ("ovos.jamband.background.volume", self.handle_background_volume),
                                  ("ovos.jamband.background.tempo", self.handle_background_tempo),
                                  ("ovos.jamband.analyse", self.handle_analyse),
                                  # an instrument tapped on the screen (gui/web/SYSTEM_image.json)
                                  (f"{self.skill_id}.toggle", self.handle_toggle)):
            self.add_event(msg_type, handler)

    def words(self) -> Words:
        lang = self.lang
        if lang not in self._words:
            self._words[lang] = Words(SKILL_ROOT / "locale", lang)
        return self._words[lang]

    @property
    def jams(self) -> Jams:
        try:
            folder = Path(self.file_system.path) / "jams"
        except Exception:
            folder = Path.home() / ".local/share/ovos-skill-jamband/jams"
        return Jams(folder, SKILL_ROOT / "jams")

    # ------------------------------------------------------------ starting
    def _band(self):
        """ovos-phal-plugin-midi's status, or None when it doesn't answer."""
        r = self.bus.wait_for_response(Message("ovos.midi.status"), "ovos.midi.status.response",
                                       timeout=MIDI_WAIT)
        if r is None or r.data.get("engine") in (None, "none"):
            return None
        return r.data

    def _new_jam(self, band, state=None, script=None) -> Jam:
        self.stop()
        self._stop_background()            # your own jam comes first
        with self._lock:
            self.jam = Jam(self._send, self.skill_id, float(band.get("latency", 0.3)), on_bar=self._on_bar,
                           state=state, script=script)
            self.jam.on_end = lambda jam=self.jam: self._ended(jam)
        self.playing_name = ""
        self.offer_save = True
        self.guided = False
        return self.jam

    @intent_handler("jam.intent")
    def handle_jam(self, message):
        utterance = message.data.get("query") or message.data.get("utterance", "")
        band = self._band()
        if not band:
            self.speak_dialog("no_midi")
            return
        w = self.words()
        style = STYLES[w.style(utterance) or DEFAULT]
        jam = self._new_jam(band)
        change = {"style": style}
        key = w.key(utterance)
        if key:
            change["key"] = key
        tempo = w.tempo(utterance)
        if tempo:
            change["tempo"] = tempo
        jam.change(**change)
        if w.has(utterance, "intro"):
            jam.intro()
        jam.start()
        self._keep_active()
        parts = w.parts(utterance)
        tune = T.find(utterance)
        if tune:
            if parts:
                jam.add(*parts)
            self._use_tune(tune)
        elif parts:
            self._add(parts)
        else:
            self.speak_dialog("start", {"style": style.title(self.lang), "key": w.spoken_key(jam.state.key)},
                              expect_response=True)

    # -- listening to music -------------------------------------------------

    def _listen_to_music(self, seconds: float = 10.0) -> dict:
        """Record the music playing in the room and say what it is: analyse.analyse()."""
        from .analyse import analyse
        got = Listen(self.bus).record(seconds)
        if not got:
            return {"error": "no recording"}
        x, sr = got
        return analyse(x, sr)

    def _heard(self, a: dict) -> dict:
        """What was heard, for heard.dialog."""
        w = self.words()
        meter = self.dialog_renderer.render(f"time_{a['beats_per_bar']}", {}) if self.dialog_renderer else ""
        return {"style": STYLES[a["style"]].title(self.lang), "key": w.spoken_key(_key(a)),
                "tempo": a["tempo"], "time": meter}

    @intent_handler("what_music.intent")
    def handle_what_music(self, message):
        """"What music is this?": listen, say what it sounds like, offer to play along."""
        self.speak_dialog("listening_music", wait=True)
        a = self._listen_to_music()
        if a.get("error"):
            self.speak_dialog("heard_nothing")
            return
        self.speak_dialog("heard", self._heard(a), wait=True)
        if self.ask_yes_no("play_along_ask") == "yes":
            self._play_along(a)

    @intent_handler("play_along.intent")
    def handle_play_along(self, message):
        """"Play along with this music": listen, then jam in its style, key and tempo."""
        self.speak_dialog("listening_music", wait=True)
        a = self._listen_to_music()
        if a.get("error"):
            self.speak_dialog("heard_nothing")
            return
        self.speak_dialog("heard", self._heard(a), wait=True)
        self._play_along(a)

    def _play_along(self, a: dict):
        band = self._band()
        if not band:
            self.speak_dialog("no_midi")
            return
        jam = self._new_jam(band)
        jam.change(style=STYLES[a["style"]], key=_key(a), tempo=int(a["tempo"]))
        jam.start()
        self._keep_active()

    def handle_analyse(self, message):
        """ovos.jamband.analyse {seconds}: listen to the music in the room and
        answer what it is (analyse.analyse()) - for other skills (the music teacher)."""
        seconds = float((message.data or {}).get("seconds") or 10.0)
        self.bus.emit(message.response(self._listen_to_music(min(20.0, max(4.0, seconds)))))

    @intent_handler("guided.intent")
    def handle_guided(self, message):
        if not self._band():
            self.speak_dialog("no_midi")
            return
        self.stop()
        self._ask("style", "guide_style", tries=2)

    @intent_handler("melody.intent")
    def handle_melody(self, message):
        utterance = message.data.get("utterance", "")
        band = self._band()
        if not band:
            self.speak_dialog("no_midi")
            return
        mel = self.words().notes(message.data.get("notes") or utterance, strict=False)
        self._melody(mel, band)

    @intent_handler("play_saved.intent")
    def handle_play_saved(self, message):
        name = message.data.get("name", "")
        found = self.jams.find(name) if name else self.jams.latest()
        if not found:
            self._say_list("not_found", {"name": name})
            return
        self._play(found)

    def _play(self, found: dict) -> bool:
        """Play a saved jam as it was; False when there is no MIDI instrument."""
        band = self._band()
        if not band:
            self.speak_dialog("no_midi")
            return False
        title = self._title(found)
        jam = self._new_jam(band, State.from_dict(found["first"]), found.get("log"))
        self.playing_name = title
        self.offer_save = False
        self.speak_dialog("playing", {"name": title}, wait=True)
        jam.start()
        self._keep_active()
        return True

    @intent_handler("surprise.intent")
    def handle_surprise(self, message):
        band = self._band()
        if not band:
            self.speak_dialog("no_midi")
            return
        w = self.words()
        rec = compose(style_name=w.style(message.data.get("utterance", "")),
                      tune_id=T.find(message.data.get("utterance", "")))
        jam = self._new_jam(band, State.from_dict(rec["first"]), rec["log"])
        tune = T.title(rec["tune"], self.lang)
        self.playing_name = f"{tune} · {STYLES[rec['style']].title(self.lang)}"
        soloists = [self._name(p) for p in rec["soloists"]]
        self.speak_dialog("surprise", {"tune": tune, "style": STYLES[rec["style"]].title(self.lang), "soloists": self._join(soloists)},
                          wait=True)
        jam.start()
        self._keep_active()

    @intent_handler("list_tunes.intent")
    def handle_tunes(self, message):
        names = [T.title(t, self.lang) for t in T.every()]
        random.shuffle(names)
        self.speak_dialog("tunes", {"names": self._join(names[:8]), "count": len(names)})

    @intent_handler("list_jams.intent")
    def handle_list(self, message):
        self._say_list("list")

    @intent_handler("delete_jam.intent")
    def handle_delete(self, message):
        name = message.data.get("name", "")
        found = self.jams.find(name)
        if not found:
            self._say_list("not_found", {"name": name})
        elif found.get("bundled"):
            self.speak_dialog("cant_delete", {"name": self._title(found)})
        else:
            self._ask("delete", "delete_ask", {"name": found["name"]}, name=found["name"])

    def _say_list(self, dialog: str, data: dict | None = None):
        names = [self._title(d) for d in self.jams.all()]
        data = dict(data or {})
        data["names"] = self._join(names[:8])
        data["count"] = len(names)
        self.speak_dialog(dialog if names or dialog != "list" else "list_empty", data)

    def _title(self, saved: dict) -> str:
        """A saved jam's name; the ones that come with the skill have one per language."""
        names = saved.get("names") or {}
        lang = self.lang.split("-")[0].lower()
        return names.get(lang) or names.get("en") or saved.get("name", "")

    def _join(self, names: list) -> str:
        if len(names) < 2:
            return "".join(names)
        word = (self.words().voc.get("and_word") or ["and"])[-1]
        return ", ".join(names[:-1]) + f" {word} " + names[-1]

    # ------------------------------------------------------------ the control panel
    def _summary(self, d: dict) -> dict:
        first = d.get("first") or {}
        try:
            key = M.Key(*first["key"]).name if first.get("key") else ""
        except Exception:
            key = ""
        return {"id": d.get("id"), "name": self._title(d), "bundled": bool(d.get("bundled")),
                "saved": d.get("saved"), "bars": d.get("bars", 0), "style": first.get("style", ""),
                "key": key, "tempo": first.get("tempo")}

    def _panel_list(self) -> dict:
        return {"jams": [self._summary(d) for d in self.jams.all()],
                "playing": self.playing_name if self.jam else ""}

    def handle_panel_list(self, message):
        self.bus.emit(message.response(self._panel_list()))

    def handle_panel_rename(self, message):
        try:
            self.jams.rename(message.data.get("id", ""), message.data.get("name", ""))
            out = self._panel_list()
        except ValueError as err:
            out = {"error": str(err)}
        self.bus.emit(message.response(out))

    def handle_panel_delete(self, message):
        if self.jams.remove(message.data.get("id", "")):
            out = self._panel_list()
        else:
            out = {"error": "not yours"}
        self.bus.emit(message.response(out))

    def handle_panel_midi(self, message):
        import base64
        d = self.jams.get(message.data.get("id", ""))
        data = self.jams.midi(d["id"]) if d else None
        self.bus.emit(message.response(
            {"name": self._title(d), "midi": base64.b64encode(data).decode("ascii")} if data
            else {"error": "not found"}))

    def handle_panel_play(self, message):
        d = self.jams.get(message.data.get("id", ""))
        if not d:
            self.bus.emit(message.response({"error": "not found"}))
            return
        # it says what it plays before it starts; the page need not wait
        threading.Thread(target=self._play, args=(d,), daemon=True).start()
        self.bus.emit(message.response({"playing": self._title(d)}))

    def handle_panel_stop(self, message):
        self.stop()
        self.bus.emit(message.response(self._panel_list()))

    # ------------------------------------------------------------ background music
    # Another skill can have the band play under what it does: a workout
    # counting in time, a game, a story. It is a quiet groove with no voice,
    # no screen and no conversation of its own - what you say still goes to
    # that skill, not to the band - and it gives way when you start a jam.
    def handle_background_start(self, message):
        """Data: style, tempo, parts (default: the style's band), volume
        (0-1), and optionally:

        - tune: a tune of the library, or "any" for one picked at random -
          then the band plays its melody, so the music differs each time
          within the style; "not": tunes to leave out (the last ones)
        - own: tunes the skill brings itself, as a tune file holds them,
          each with an "id" (a workout's own themes): "tune" may name one,
          and "any" picks among them too
        - intro: bars the band plays before the top (the tune's last
          chords, leading in; no melody yet). The band builds up in it: the
          parts come in one after another, in the order given, all of them
          by the top (unless build is false)
        - lang: the language to name the tune in ("title" in the answer)
        - steady: true - the MIDI plugin does not turn this music down
          while OVOS speaks (it is quiet already, and the counting goes on)

        Answer: ok, and the beat grid - bar_start (wall time, time.time(),
        when the first bar starts), tempo, beats_per_bar, top_start (when
        the intro is over), tune - or error: "busy" (a jam is playing) or
        "no_midi"."""
        d = message.data or {}
        if self.jam and self.jam.running:
            self.bus.emit(message.response({"ok": False, "error": "busy"}))
            return
        band = self._band()
        if not band:
            self.bus.emit(message.response({"ok": False, "error": "no_midi"}))
            return
        style = STYLES.get(str(d.get("style") or "").lower(), STYLES[DEFAULT])
        try:
            tempo = int(min(220, max(40, float(d.get("tempo") or style.tempo))))
        except (TypeError, ValueError):
            tempo = style.tempo
        parts = [p for p in (d.get("parts") or style.band) if p in PARTS] or list(style.band)
        try:
            volume = min(1.0, max(0.0, float(d.get("volume", BACKGROUND_VOLUME))))
        except (TypeError, ValueError):
            volume = BACKGROUND_VOLUME
        who = str(d.get("source") or (message.context or {}).get("skill_id") or "")
        try:
            intro = max(0, min(8, int(d.get("intro") or 0)))
        except (TypeError, ValueError):
            intro = 0
        steady = bool(d.get("steady"))
        self._stop_background()
        latency = float(band.get("latency", 0.3))
        state = State(style=style, key=style.key, tempo=tempo, parts=parts, tempo_chosen=True)
        own = {}
        for t in d.get("own") or []:
            t = T.checked(t) if isinstance(t, dict) and t.get("id") else None
            if t:
                own[str(t["id"])] = t
        tune = self._background_tune(d.get("tune"), d.get("not") or [], own)
        if tune:
            t = own.get(tune) or T.every()[tune]
            state.key = T.key_of(t)
            state.key_chosen = True
            state.melody = T.melody_of(t)
            state.chords = chords_of(t, state.melody, state.key, style.name)
            state.lead = LEADS.get(style.name, "piano")
        send = self._send
        if steady:       # not turned down while OVOS speaks (ovos-phal-plugin-midi 0.3.0a3)
            def send(msg_type, data, _send=self._send):
                _send(msg_type, {**data, "duck": False} if msg_type == "ovos.midi.events" else data)
        jam = Jam(send, f"{self.skill_id}.background", latency, state=state)
        jam.bar_start = time.time() + latency + 0.5        # the grid is known before it starts
        if intro:
            # the last bars of the chords lead in; the top (and the melody) after them
            jam.top = intro
            jam.quiet_until = intro
            if d.get("build", True) and len(parts) > 1:
                # the band builds up: a part or two more each bar, everyone by the top
                counts = [max(1, -(-(k + 1) * len(parts) // intro)) for k in range(intro)]
                state.parts = parts[:counts[0]]
                jam.script = [{"bar": k, "do": "change", "args": encode_change({"parts": parts[:counts[k]]})}
                              for k in range(1, intro) if counts[k] != counts[k - 1]]
        self._volume(jam.source, volume, send)
        title = ""
        if tune:
            title = T.title_of(own.get(tune) or T.every()[tune], str(d.get("lang") or self.lang or "en"))
        with self._lock:
            self.background = {"jam": jam, "for": who, "intro": intro, "tune": tune or "", "send": send,
                               "title": title}
        jam.start()
        self.bus.emit(message.response(self._background_info()))

    def handle_background_stop(self, message):
        """Data: finish (default true: end on a last chord at the next bar line)."""
        finish = (message.data or {}).get("finish", True)
        self.bus.emit(message.response({"ok": self._stop_background(bool(finish))}))

    def handle_background_volume(self, message):
        """Data: volume (0-1). Louder or quieter from now, without a stop."""
        bg = self.background
        if not bg or not bg["jam"].running:
            self.bus.emit(message.response({"ok": False, "playing": False}))
            return
        try:
            volume = min(1.0, max(0.0, float((message.data or {}).get("volume"))))
        except (TypeError, ValueError):
            self.bus.emit(message.response({"ok": False, "error": "volume"}))
            return
        self._volume(bg["jam"].source, volume, bg.get("send"))
        self.bus.emit(message.response({**self._background_info(), "volume": volume}))

    def handle_background_tempo(self, message):
        """Data: tempo. Faster or slower from the next bar line, without a
        stop (practising a dance: slow, then a little faster each time).
        Answer: as status - the new beat grid, where bar n (from the change
        on) starts at bar_start + n x beats_per_bar x 60 / tempo - with
        change_bar and change_start: the bar the new tempo begins on, and
        when (wall time)."""
        bg = self.background
        if not bg or not bg["jam"].running:
            self.bus.emit(message.response({"ok": False, "playing": False}))
            return
        try:
            tempo = int(min(220, max(40, float((message.data or {}).get("tempo")))))
        except (TypeError, ValueError):
            self.bus.emit(message.response({"ok": False, "error": "tempo"}))
            return
        jam = bg["jam"]
        jam.change(tempo=tempo)
        with jam.lock:
            bar, start = jam.changed_at or (jam.bar, jam.bar_start)
        self.bus.emit(message.response({**self._background_info(), "change_bar": bar, "change_start": start}))

    def handle_background_status(self, message):
        self.bus.emit(message.response(self._background_info()))

    def _background_info(self) -> dict:
        bg = self.background
        if not bg or not bg["jam"].running:
            return {"ok": False, "playing": False}
        jam = bg["jam"]
        with jam.lock:
            # the grid: bar `jam.bar` starts at jam.bar_start, so bar 0 started this long before
            first = jam.bar_start - jam.bar * jam.bar_seconds
        return {"ok": True, "playing": True, "for": bg["for"], "bar_start": first,
                "top_start": first + bg.get("intro", 0) * jam.bar_seconds,
                "tempo": jam.state.tempo, "beats_per_bar": jam.beats_per_bar, "style": jam.state.style.name,
                "key": jam.state.key.name, "parts": list(jam.state.parts), "tune": bg.get("tune", ""), "title": bg.get("title", "")}

    def _stop_background(self, finish: bool = False) -> bool:
        with self._lock:
            bg, self.background = self.background, None
        if not bg:
            return False
        jam = bg["jam"]
        if finish and jam.running:
            jam.finish()
            after = 2 * jam.bar_seconds + 3      # the last chord rings out first
        else:
            jam.stop()
            after = 0.2
        # back to full volume for whatever plays next
        t = threading.Timer(after, self._volume, (jam.source, 100 / 127, bg.get("send")))
        t.daemon = True
        t.start()
        return True

    def _volume(self, source: str, volume: float, send=None):
        channels = sorted(set(CHANNEL.values()) | {LEAD_CHANNEL})       # the melody too
        events = [["cc", 0, ch, 7, round(127 * volume)] for ch in channels]
        (send or self._send)("ovos.midi.events", {"source": source, "at": time.time(), "events": events})

    @staticmethod
    def _background_tune(asked, avoid, own=None) -> str | None:
        """The tune a background plays: one of the library's (free to use)
        or of the skill's own, by its id, or any but those in `avoid`; None
        for none."""
        if not asked:
            return None
        library = sorted(T.TUNES) + sorted(own or {})
        if asked in library:
            return asked
        if asked != "any":
            return None
        choices = [t for t in library if t not in set(avoid)] or library
        return random.choice(choices)

    # ------------------------------------------------------------ questions
    def _ask(self, what: str, dialog: str, data: dict | None = None, **more):
        self.asking = {"what": what, "until": time.time() + ANSWER_WAIT, **more}
        self.speak_dialog(dialog, data or {}, expect_response=True)
        self._keep_active()

    def _asked(self):
        a = self.asking
        if a and time.time() > a["until"]:
            self.asking = a = None
        return a

    def answer(self, utterance: str) -> bool:
        """The answer to what Emkay asked; False when it isn't one (then it may be a command)."""
        a = self._asked()
        w = self.words()
        yes, no = w.has(utterance, "yes"), w.has(utterance, "no")
        what = a["what"]
        if what == "style":
            style = w.style(utterance)
            if not style and (w.has(utterance, "you_choose") or a.get("tries", 1) <= 1):
                style = random.choice(list(STYLES))
            if not style:
                self._ask("style", "guide_style_again", tries=a.get("tries", 1) - 1)
                return True
            self._ask("key", "guide_key", {"style": STYLES[style].title(self.lang)}, style=style)
            return True
        if what == "key":
            band = self._band()
            if not band:
                self.asking = None
                self.speak_dialog("no_midi")
                return True
            style = STYLES[a["style"]]
            key = w.key(utterance) or w.bare_key(utterance)
            if not key and w.has(utterance, "minor"):
                key = M.Key(style.key.tonic, True)
            jam = self._new_jam(band)
            jam.change(style=style, **({"key": key} if key else {}))
            self.guided = True
            first = style.band[0]
            jam.add(first)
            jam.start()
            self.asking = None
            self._next_part(intro=True)
            return True
        if what == "next_part":
            if no:
                self.asking = None
                self.guided = False
                self.speak_dialog("guide_free", expect_response=True)
                return True
            if yes:
                self.asking = None
                self._add([a["part"]])
                return True
            return False
        if what == "save":
            if yes:
                self._ask("name", "save_name", recording=a.get("recording"))
                return True
            if no:
                self.asking = None
                self.speak_dialog("ok")
                return True
            return False
        if what == "name":
            name = utterance.strip().strip(".!?")
            if not name:
                return False
            self.asking = None
            self._save(name, a.get("recording"))
            return True
        if what == "delete":
            self.asking = None
            if yes:
                self.jams.delete(a["name"])
                self.speak_dialog("deleted", {"name": a["name"]})
            else:
                self.speak_dialog("ok")
            return True
        return False

    def _next_part(self, intro=False):
        """Guided: offer the next instrument of the style's band."""
        jam = self.jam
        if not jam:
            return
        missing = [p for p in jam.state.style.band if p not in jam.state.parts]
        if not missing:
            self.guided = False
            self.speak_dialog("guide_done", expect_response=True)
            return
        part = missing[0]
        data = {"part": self._name(part), "first": self._name(jam.state.parts[0]) if jam.state.parts else "",
                "style": jam.state.style.title(self.lang), "key": self.words().spoken_key(jam.state.key)}
        self._ask("next_part", "guide_first" if intro else "guide_next", data, part=part)

    # ------------------------------------------------------------ while it plays
    def can_converse(self, message=None) -> bool:
        """OVOS asks first: is this sentence for the band?"""
        utterances = (message.data.get("utterances") if message else None) or []
        if self.answer_wanted(message):              # a question waits for its answer (asking.py)
            return True
        if self._asked():
            return True
        if not self.jam or not self.jam.running:
            return False
        return not utterances or any(self.understand(u) for u in utterances)

    def converse(self, message=None):
        if message is None:
            return False
        if self.take_answer(message):
            return True
        for utterance in message.data.get("utterances") or []:
            if self._asked() and self.answer(utterance):
                return True
            if not self.jam or not self.jam.running:
                continue
            action = self.understand(utterance)
            if action:
                self.asking = None
                if self.jam.take_over():
                    self.speak_dialog("take_over")
                    self.playing_name = ""
                    self.offer_save = True        # changed: a new jam, to save if you like
                self.do(*action)
                return True
        return False

    def understand(self, utterance: str):
        """What `utterance` asks of the band: (what, value), or None."""
        w, st = self.words(), self.jam.state
        if w.has(utterance, "save"):
            return ("save", self._name_in(utterance))
        if w.has(utterance, "finish"):
            return ("finish", None)
        tune = T.find(utterance)
        if tune:
            return ("tune", tune)
        notes = w.notes(utterance)
        if notes:
            return ("notes", notes)
        parts = w.parts(utterance)
        if w.has(utterance, "melody"):
            if parts and w.has(utterance, "on"):
                return ("lead", parts[0])
            return ("melody", w.notes(utterance, strict=False))
        if w.has(utterance, "solo"):
            return ("solo", parts[0] if parts else None)
        if w.has(utterance, "break"):
            return ("break", None)
        if w.has(utterance, "top"):
            return ("top", None)
        if w.has(utterance, "intro"):
            return ("intro", None)
        if w.has(utterance, "remove") and parts:
            return ("remove", parts)
        if w.has(utterance, "everyone"):
            return ("everyone", st.style.band)
        if parts:
            return ("add", parts)
        style = w.style(utterance)
        if style and STYLES[style] is not st.style:
            return ("style", style)
        key = w.key(utterance)
        if key:
            return ("key", key)
        tempo = w.tempo(utterance)
        if tempo:
            return ("tempo", tempo)
        if w.has(utterance, "faster"):
            return ("faster", None)
        if w.has(utterance, "slower"):
            return ("slower", None)
        if self.guided and (w.has(utterance, "yes")):
            missing = [p for p in st.style.band if p not in st.parts]
            if missing:
                return ("add", missing[:1])
        return None

    def _name_in(self, utterance: str) -> str:
        """"save it as Friday blues" -> "Friday blues" (the words after "as")."""
        w = self.words()
        low = utterance.lower()
        for word in sorted(w.voc.get("as_word", []), key=len, reverse=True):
            i = low.find(f" {word} ")
            if i >= 0:
                return utterance[i + len(word) + 2:].strip().strip(".!?")
        return ""

    def do(self, what, value):
        w, jam = self.words(), self.jam
        if what == "finish":
            self._finish()
        elif what == "save":
            if value:
                self._save(value, jam.recording())
            else:
                self._ask("name", "save_name", recording=jam.recording())
        elif what == "notes":
            self._use_melody(value)
        elif what == "tune":
            self._use_tune(value)
        elif what == "melody":
            if value:
                self._use_melody(value)
            else:
                threading.Thread(target=self._hear_melody, daemon=True).start()
        elif what == "lead":
            jam.change(lead=value)
            self.speak_dialog("lead", {"part": self._name(value)}, expect_response=True)
        elif what == "solo":
            part = value or (jam.state.lead if jam.state.melody else jam.state.style.soloists[0])
            jam.solo_for(part)
            self.speak_dialog("solo", {"part": self._name(part)}, expect_response=True)
        elif what == "break":
            jam.brk()
            self.speak_dialog("break", expect_response=True)
        elif what == "top":
            jam.from_the_top()
            self.speak_dialog("top", expect_response=True)
        elif what == "intro":
            jam.intro()
            self.speak_dialog("intro", expect_response=True)
        elif what == "remove":
            gone = jam.remove(*value)
            if gone:
                self.speak_dialog("removed", {"part": self._name(gone[0])}, expect_response=True)
        elif what in ("everyone", "add"):
            self._add(value, everyone=what == "everyone")
        elif what == "style":
            jam.change(style=STYLES[value])
            self.speak_dialog("style", {"style": STYLES[value].title(self.lang)}, expect_response=True)
        elif what == "key":
            if jam.state.melody:     # your melody moves with it
                semis = (value.tonic - jam.state.key.tonic + 6) % 12 - 6
                mel = jam.state.melody.transposed(semis)
                jam.change(key=value, melody=mel, chords=self._chords(mel, value))
            else:
                jam.change(key=value)
            self.speak_dialog("key", {"key": w.spoken_key(value)}, expect_response=True)
        elif what == "tempo":
            jam.change(tempo=value)
            self.speak_dialog("tempo", {"tempo": jam.state.tempo}, expect_response=True)
        else:
            up = what == "faster"
            jam.change(tempo=round(jam.state.tempo * (1.12 if up else 0.89)))
            self.speak_dialog(what, expect_response=True)

    def command(self, utterance: str) -> bool:
        """Do what `utterance` asks of the band; False when it asks nothing of it."""
        action = self.understand(utterance)
        if action:
            self.do(*action)
        return bool(action)

    def _add(self, parts, everyone=False):
        new = self.jam.add(*parts)
        if not new:
            self.speak_dialog("what_else", expect_response=True)
            return
        comment = "in_band" if everyone or len(new) >= 3 else f"in_{new[-1]}"
        if self.guided:
            self.speak_dialog(comment, wait=True)
            self._next_part()
        else:
            self.speak_dialog(comment, expect_response=True)

    def _name(self, part: str) -> str:
        return self.dialog_renderer.render(f"name_{part}", {}) if self.dialog_renderer else part

    def _finish(self):
        """A big last chord on the next bar line (then _ended)."""
        self.jam.finish()

    def _ended(self, jam):
        """The last chord has rung: thanks - and an offer to save the jam."""
        if self.jam is not jam:
            return
        self.jam = None
        self.gui.release()
        rec = jam.recording()
        if self.offer_save and rec["bars"] >= SAVE_AFTER_BARS:
            self.speak_dialog("the_end", wait=True)
            self._ask("save", "save_ask", recording=rec)
        else:
            self.speak_dialog("the_end")
        self.playing_name = ""

    def _save(self, name: str, recording: dict | None):
        name = name[:1].upper() + name[1:]            # "sunday reggae" from the STT: "Sunday reggae"
        if not recording:
            self.speak_dialog("ok")
            return
        self.jams.save(name, recording, lang=self.lang)
        self.speak_dialog("saved", {"name": name}, expect_response=bool(self.jam and self.jam.running))

    # ------------------------------------------------------------ your melody
    def _chords(self, mel: M.Melody, key) -> list:
        style = self.jam.state.style.name if self.jam else DEFAULT
        return [key.chord(d) for d in M.fit_chords(mel, key, style)]

    def _use_melody(self, mel: M.Melody, key=None, chords=None, tune: str = ""):
        """The band plays `mel`: in its key, with chords that suit it, the lead on top."""
        jam = self.jam
        key = key or M.key_of(mel.notes)
        lead = jam.state.lead if jam.state.melody else LEADS.get(jam.state.style.name, "piano")
        jam.change(melody=mel, key=key, chords=chords or self._chords(mel, key), lead=lead)
        if not any(p in jam.state.parts for p in ("bass", "piano", "guitar", "organ", "bandoneon")):
            jam.add(*[p for p in jam.state.style.band[:3] if p not in jam.state.parts])
        jam.intro()
        if tune:
            self.speak_dialog("tune", {"tune": tune, "style": jam.state.style.title(self.lang), "part": self._name(lead)},
                              expect_response=True)
        else:
            self.speak_dialog("got_melody", {"count": len(mel.notes), "key": self.words().spoken_key(key),
                                             "part": self._name(lead)}, expect_response=True)

    def _use_tune(self, tune_id: str):
        mel, key = T.melody(tune_id), T.key(tune_id)
        chords = chords_for(tune_id, mel, key, self.jam.state.style.name)
        self._use_melody(mel, key, chords, T.title(tune_id, self.lang))

    def _melody(self, mel, band):
        """From the melody intent: notes said, or hum/play them now; then a jam around it."""
        if not self.jam or not self.jam.running:
            jam = self._new_jam(band)
            jam.change(style=STYLES[DEFAULT])
            jam.start()
            self._keep_active()
        if mel:
            self._use_melody(mel)
        else:
            self._hear_melody()

    def _hear_melody(self):
        """Quiet, please: Emkay listens to your humming (or your keyboard)."""
        jam = self.jam
        if not jam or self.listening:
            return
        self.listening = True
        try:
            jam.silent(True)
            self.speak_dialog("hum_now", wait=True)
            mel, _tempo, key = Listen(self.bus).hear(jam.state.tempo, meter=jam.state.style.meter)
            jam.silent(False)
            if mel and len(mel.notes) >= 2:
                self._use_melody(mel, key)
            else:
                self.speak_dialog("didnt_hear", expect_response=True)
        finally:
            self.listening = False
            if jam:
                jam.silent(False)

    def _keep_active(self):
        """What is said goes to the jam first (converse) while it plays."""
        activate = getattr(self, "activate", None) or getattr(self, "make_active", None)
        if activate:
            try:
                activate()
            except Exception:
                pass

    # ------------------------------------------------------------ bus and screen
    def _send(self, msg_type: str, data: dict):
        self.bus.emit(Message(msg_type, data, {"skill_id": self.skill_id}))

    def _on_bar(self, bar, chord, next_chord):
        jam = self.jam
        if not jam or not jam.running:
            return
        if bar % KEEP_ACTIVE_BARS == 0:
            self._keep_active()
        st = jam.state
        prog = st.progression()
        pos = jam.position(bar)
        upcoming = [prog[(pos + k) % len(prog)] for k in range(1, 5)]
        names = {p: self._name(p) for p in PARTS}
        meter = f" · {st.style.meter}/4" if st.style.meter != 4 else ""
        title = f"{st.style.title(self.lang).capitalize()} · {st.key.name} · {st.tempo} bpm{meter}"
        if self.playing_name:
            title = f"▶ {self.playing_name} · " + title
        note = ""
        if jam.soloing:
            note = f"SOLO · {names.get(jam.soloing, jam.soloing)}"
        elif bar == jam.break_bar:
            note = "BREAK"
        elif st.melody and bar >= jam.quiet_until:
            note = f"♪ {names.get(st.lead, st.lead)}"
        lit = list(st.parts)                       # and who plays your melody, or the solo
        if jam.soloing:
            lit.append(jam.soloing)
        elif st.melody and bar >= jam.quiet_until:
            lit.append(st.lead)
        self.gui["image"] = screen.render(title, chord, upcoming, lit, names, note)
        # the same, as data, for a GUI that draws the skill's own page (gui/web/SYSTEM_image.json,
        # ovos-gui-web): the instruments are tapped to come in or leave
        self.gui["heading"] = title
        self.gui["chord"] = chord.name
        self.gui["upcoming"] = "  ".join(c.name for c in upcoming)
        self.gui["note"] = note
        self.gui["band"] = self._band_page(lit, names)
        if bar == 0:
            self.gui["title"] = ""
            self.gui["caption"] = ""
            self.gui["fill"] = "PreserveAspectFit"
            self.gui["background_color"] = screen.BG
            self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)

    def _band_page(self, lit, names) -> list:
        return [{"part": p, "name": names.get(p, p), "icon": screen.ICON[p], "on": p in lit} for p in PARTS]

    def handle_toggle(self, message):
        """An instrument tapped on the screen: it comes in, or leaves, from the next bar."""
        jam = self.jam
        part = (message.data or {}).get("part")
        if not jam or not jam.running or part not in PARTS:
            return
        if part in jam.state.parts:
            jam.remove(part)
            now = [p for p in jam.state.parts if p != part]
        else:
            jam.add(part)
            now = list(jam.state.parts) + [part]
        # lit at once; the band itself changes on the next bar
        self.gui["band"] = self._band_page(now, {p: self._name(p) for p in PARTS})
        self._keep_active()

    def can_stop(self, message=None) -> bool:
        """ovos-workshop 8 asks before it stops a skill: only while the band plays."""
        return self.jam is not None or self.is_asking()

    def stop(self):
        asking = self.is_asking()
        self.wake()                                   # a question waiting now ends
        with self._lock:
            jam, self.jam = self.jam, None
        self.playing_name = ""
        self.offer_save = True
        self.guided = False
        if jam is None:
            return asking
        jam.stop()
        self.gui.release()
        return True


def _key(a: dict):
    """The Key of an analysis ({"key": "Am", ...})."""
    from .music import NAMES, Key
    name = a["key"][:-1] if a.get("minor") else a["key"]
    return Key(NAMES.index(name), bool(a.get("minor")))
