import time
from unittest.mock import MagicMock

import pytest
from ovos_bus_client.message import Message

import ovos_skill_jamband as sk
from ovos_skill_jamband import tunes as T

from conftest import ROOT


@pytest.fixture
def skill(monkeypatch, tmp_path):
    monkeypatch.setattr(sk.OVOSSkill, "__init__", lambda self, *a, **k: None)
    monkeypatch.setattr(sk.ConversationalSkill, "__init__", lambda self, *a, **k: None)
    monkeypatch.setattr(sk.JamBandSkill, "activate", lambda self, *a, **k: None, raising=False)
    s = sk.JamBandSkill()
    s.skill_id = "ovos-skill-jamband.test"
    monkeypatch.setattr(sk.JamBandSkill, "lang", "en-US", raising=False)
    bus = MagicMock()
    bus.band = {"engine": "builtin", "latency": 0.05, "clips": True}
    bus.wait_for_response.side_effect = lambda msg, reply, timeout=None: Message(reply, bus.band) if bus.band else None
    monkeypatch.setattr(sk.JamBandSkill, "bus", bus, raising=False)
    monkeypatch.setattr(sk.JamBandSkill, "gui", MagicMock(), raising=False)
    monkeypatch.setattr(sk.JamBandSkill, "dialog_renderer", MagicMock(render=lambda n, d: n[5:]), raising=False)
    s.speak_dialog = MagicMock()
    s.file_system = MagicMock(path=str(tmp_path))
    yield s
    s.stop()


def said(skill):
    return [c[0][0] for c in skill.speak_dialog.call_args_list]


def sent(skill, t):
    return [c[0][0].data for c in skill.bus.emit.call_args_list if c[0][0].msg_type == t]


def test_lets_jam_then_drums_then_bass_then_everyone(skill):
    skill.handle_jam(MagicMock(data={"utterance": "let's jam a blues in E"}))
    name, data = skill.speak_dialog.call_args[0]
    assert name == "start" and data == {"style": "blues", "key": "E major"}
    assert skill.speak_dialog.call_args[1]["expect_response"]
    for words, comment in (("drums", "in_drums"), ("and now a bass", "in_bass"), ("the whole band", "in_band")):
        assert skill.converse(Message("", {"utterances": [words]}))
        assert said(skill)[-1] == comment
    assert set(skill.jam.state.parts) >= {"drums", "bass", "piano", "guitar", "organ"}
    time.sleep(0.2)
    assert sent(skill, "ovos.midi.events")


def test_changes_while_it_plays(skill):
    skill.handle_jam(MagicMock(data={"utterance": "let's jam"}))
    skill.converse(Message("", {"utterances": ["drums and piano"]}))
    tempo = skill.jam.state.tempo
    assert skill.converse(Message("", {"utterances": ["faster"]})) and skill.jam.state.tempo > tempo
    assert skill.converse(Message("", {"utterances": ["make it reggae"]})) and skill.jam.state.style.name == "reggae"
    assert skill.converse(Message("", {"utterances": ["in G minor"]})) and skill.jam.state.key.name == "Gm"
    assert skill.converse(Message("", {"utterances": ["no more piano"]})) and skill.jam.state.parts == ["drums"]
    assert said(skill)[-1] == "removed"
    assert not skill.converse(Message("", {"utterances": ["what's the weather like"]}))


def test_finish_and_thanks(skill):
    skill.handle_jam(MagicMock(data={"utterance": "jam a swing with drums at 200"}))
    assert skill.jam.state.parts == ["drums"] and skill.jam.state.tempo == 200
    skill.converse(Message("", {"utterances": ["let's finish"]}))
    time.sleep(2 * skill.jam.bar_seconds if skill.jam else 3)
    assert "the_end" in said(skill) and skill.jam is None


def test_no_band(skill):
    skill.bus.band = None
    skill.handle_jam(MagicMock(data={"utterance": "let's jam"}))
    skill.speak_dialog.assert_called_with("no_midi")
    assert skill.jam is None


def test_not_jamming_converse_says_nothing(skill):
    assert skill.converse(Message("", {"utterances": ["drums"]})) is False
    assert skill.can_converse(Message("", {"utterances": ["drums"]})) is False


def test_can_converse_only_for_the_band(skill):
    """OVOS asks the skill first whether a sentence is for it."""
    skill.handle_jam(MagicMock(data={"utterance": "let's jam"}))
    assert skill.can_converse(Message("", {"utterances": ["drums"]}))
    assert skill.can_converse(Message("", {"utterances": ["make it funky"]}))
    assert not skill.can_converse(Message("", {"utterances": ["what time is it"]}))
    assert issubclass(sk.JamBandSkill, sk.ConversationalSkill)


def test_locales_match():
    langs = sorted(p.name for p in (ROOT / "locale").iterdir())
    assert langs == ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO",
                     "nl-NL", "pt-BR", "pt-PT", "sv-SE"]
    files = {p.name for p in (ROOT / "locale" / "en-US").iterdir()}
    for lang in langs:
        assert {p.name for p in (ROOT / "locale" / lang).iterdir()} == files, lang


def say(skill, words):
    return skill.converse(Message("", {"utterances": [words]}))


def test_guided(skill):
    skill.handle_guided(MagicMock(data={"utterance": "help me make a jam"}))
    assert said(skill)[-1] == "guide_style" and skill.can_converse(Message("", {"utterances": ["blues"]}))
    assert say(skill, "a blues please") and said(skill)[-1] == "guide_key"
    assert say(skill, "E") and skill.jam.state.key.name == "E" and skill.jam.state.parts == ["drums"]
    assert said(skill)[-1] == "guide_first"
    assert say(skill, "yes") and skill.jam.state.parts == ["drums", "bass"] and said(skill)[-1] == "guide_next"
    assert say(skill, "no thanks") and said(skill)[-1] == "guide_free"
    assert say(skill, "a guitar solo") and said(skill)[-1] == "solo" and skill.jam.solo["part"] == "guitar"


def test_finish_save_and_play_again(skill, monkeypatch, tmp_path):
    monkeypatch.setattr(sk, "SAVE_AFTER_BARS", 0)
    skill.handle_jam(MagicMock(data={"utterance": "jam a funk with drums at 220"}))
    assert say(skill, "a break") and said(skill)[-1] == "break"
    say(skill, "let's finish")
    time.sleep(3 * 60 * 4 / 220)
    assert said(skill)[-2:] == ["the_end", "save_ask"]
    assert say(skill, "yes") and said(skill)[-1] == "save_name"
    assert say(skill, "Friday funk") and said(skill)[-1] == "saved"
    assert (tmp_path / "jams" / "friday-funk.json").exists() and (tmp_path / "jams" / "friday-funk.mid").exists()
    skill.handle_play_saved(MagicMock(data={"name": "friday funk"}))
    assert said(skill)[-1] == "playing" and skill.jam.state.style.name == "funk"
    skill.handle_play_saved(MagicMock(data={"name": "kaffeblues"}))      # one that came with it, by its Danish name
    assert said(skill)[-1] == "playing" and skill.jam.replaying and skill.jam.state.style.name == "blues"
    assert say(skill, "faster") and "take_over" in said(skill)[-2:] and not skill.jam.replaying


def test_a_tune_everybody_knows(skill):
    skill.handle_jam(MagicMock(data={"utterance": "jam a reggae over frere jacques"}))
    assert said(skill)[-1] == "tune" and skill.jam.state.melody and skill.jam.state.style.name == "reggae"
    assert skill.jam.state.key.name == "C" and len(skill.jam.state.chords) == 8
    assert say(skill, "now ode to joy") and skill.jam.state.melody.bars == 8


def test_said_notes_while_jamming(skill):
    skill.handle_jam(MagicMock(data={"utterance": "let's jam with drums"}))
    assert say(skill, "the notes are A C E A G E") and said(skill)[-1] == "got_melody"
    assert skill.jam.state.melody.pitches()[0] % 12 == 9 and skill.jam.state.lead == "sax"
    assert say(skill, "the melody on guitar") and skill.jam.state.lead == "guitar"


def test_surprise_and_the_lists(skill):
    skill.handle_surprise(MagicMock(data={"utterance": "surprise me"}))
    assert said(skill)[-1] == "surprise" and skill.jam.replaying and skill.jam.state.melody
    skill.stop()
    skill.handle_list(MagicMock(data={}))
    name, data = skill.speak_dialog.call_args[0]
    assert name == "list" and data["count"] >= 5 and "Coffee blues" in data["names"]
    skill.handle_tunes(MagicMock(data={}))
    assert said(skill)[-1] == "tunes"
    skill.handle_delete(MagicMock(data={"name": "coffee blues"}))
    assert said(skill)[-1] == "cant_delete"


def test_in_danish(skill, monkeypatch):
    monkeypatch.setattr(sk.JamBandSkill, "lang", "da-DK", raising=False)
    skill.handle_jam(MagicMock(data={"utterance": "lad os jamme en reggae over mester jakob"}))
    assert said(skill)[-1] == "tune" and skill.jam.state.style.name == "reggae" and skill.jam.state.melody
    assert say(skill, "en guitar solo") and skill.jam.solo["part"] == "guitar"
    assert say(skill, "et break") and said(skill)[-1] == "break"
    assert say(skill, "forfra") and said(skill)[-1] == "top"
    assert say(skill, "tonerne er a c e a") and said(skill)[-1] == "got_melody"
    assert say(skill, "melodien på trompeter") and skill.jam.state.lead == "brass"
    assert say(skill, "gem det som fredagsreggae") and said(skill)[-1] == "saved"


def test_in_swedish(skill, monkeypatch):
    monkeypatch.setattr(sk.JamBandSkill, "lang", "sv-SE", raising=False)
    skill.handle_jam(MagicMock(data={"utterance": "nu jammar vi en reggae över broder jakob"}))
    assert said(skill)[-1] == "tune" and skill.jam.state.style.name == "reggae" and skill.jam.state.melody
    assert say(skill, "ett solo på gitarr") and skill.jam.solo["part"] == "guitar"
    assert say(skill, "från början") and said(skill)[-1] == "top"
    assert say(skill, "tonerna är a c e a") and said(skill)[-1] == "got_melody"
    assert say(skill, "melodin på trumpeter") and skill.jam.state.lead == "brass"


# ------------------------------------------------------------ background music for other skills
def _ask(skill, msg_type, data=None):
    skill.bus.emit.reset_mock()
    getattr(skill, {"ovos.jamband.background.start": "handle_background_start",
                    "ovos.jamband.background.stop": "handle_background_stop",
                    "ovos.jamband.background.status": "handle_background_status",
                    "ovos.jamband.background.volume": "handle_background_volume",
                    "ovos.jamband.background.tempo": "handle_background_tempo"}[msg_type])(
        Message(msg_type, data or {}, {"skill_id": "ovos-skill-exercise-coach.test"}))
    return [c[0][0] for c in skill.bus.emit.call_args_list if c[0][0].msg_type == msg_type + ".response"][-1].data


def test_background_plays_under_another_skill(skill):
    before = time.time()
    answer = _ask(skill, "ovos.jamband.background.start", {"style": "bossa", "tempo": 120, "volume": 0.3})
    assert answer["ok"] and answer["tempo"] == 120 and answer["beats_per_bar"] == 4
    assert answer["style"] == "bossa" and answer["for"] == "ovos-skill-exercise-coach.test"
    assert before < answer["bar_start"] < before + 2
    time.sleep(0.2)
    events = sent(skill, "ovos.midi.events")
    assert events[0]["events"][0][:4] == ["cc", 0, 1, 7] and events[0]["events"][0][4] == round(127 * 0.3)
    assert any(e["events"] and e["at"] == answer["bar_start"] for e in events[1:])
    # no voice, no screen, and what you say is not for the band
    skill.speak_dialog.assert_not_called()
    skill.gui.show_page.assert_not_called()
    assert not skill.can_converse(Message("", {"utterances": ["faster"]}))
    status = _ask(skill, "ovos.jamband.background.status")
    assert status["playing"] and status["bar_start"] == answer["bar_start"]


def test_background_stops_and_gives_way(skill):
    _ask(skill, "ovos.jamband.background.start", {"style": "pop", "parts": ["drums", "piano", "nope"]})
    assert skill.background["jam"].state.parts == ["drums", "piano"]
    assert _ask(skill, "ovos.jamband.background.stop", {"finish": False})["ok"]
    assert skill.background is None
    assert not _ask(skill, "ovos.jamband.background.status")["playing"]
    # your own jam comes first: a background groove ends when you start one ...
    _ask(skill, "ovos.jamband.background.start", {})
    bg = skill.background["jam"]
    skill.handle_jam(MagicMock(data={"utterance": "let's jam"}))
    assert skill.background is None and not bg.running
    # ... and none starts while you jam
    assert _ask(skill, "ovos.jamband.background.start", {})["error"] == "busy"


def test_background_needs_the_band(skill):
    skill.bus.band = None
    assert _ask(skill, "ovos.jamband.background.start", {})["error"] == "no_midi"


def test_background_volume(skill):
    assert not _ask(skill, "ovos.jamband.background.volume", {"volume": 0.5})["ok"]
    _ask(skill, "ovos.jamband.background.start", {"volume": 0.3})
    skill.bus.emit.reset_mock()
    answer = _ask(skill, "ovos.jamband.background.volume", {"volume": 0.8})
    assert answer["ok"] and answer["volume"] == 0.8
    _ask(skill, "ovos.jamband.background.stop", {"finish": False})


def test_background_tempo_changes_on_the_next_bar(skill):
    assert not _ask(skill, "ovos.jamband.background.tempo", {"tempo": 100})["ok"]
    first = _ask(skill, "ovos.jamband.background.start", {"style": "waltz", "tempo": 90})
    time.sleep(0.3)
    answer = _ask(skill, "ovos.jamband.background.tempo", {"tempo": 120})
    assert answer["ok"] and answer["tempo"] == 120 and answer["beats_per_bar"] == 3
    bar_s = 3 * 60 / 120
    # the grid holds from the change on: the change bar starts where the formula says
    assert answer["change_start"] == pytest.approx(answer["bar_start"] + answer["change_bar"] * bar_s)
    assert answer["change_start"] >= first["bar_start"]
    assert _ask(skill, "ovos.jamband.background.status")["bar_start"] == pytest.approx(answer["bar_start"])
    assert skill.background["jam"].state.tempo == 120
    assert _ask(skill, "ovos.jamband.background.tempo", {"tempo": "fast"})["error"] == "tempo"
    _ask(skill, "ovos.jamband.background.stop", {"finish": False})


def test_background_plays_a_tune_with_an_intro(skill):
    """Music that differs each time within its style: a tune of the
    library, led in by its last chords; steady under the speech."""
    answer = _ask(skill, "ovos.jamband.background.start",
                  {"style": "march", "tempo": 120, "tune": "any", "not": ["saints"], "intro": 2, "steady": True})
    jam = skill.background["jam"]
    assert answer["tune"] in T.TUNES and answer["tune"] != "saints"
    assert jam.state.melody is not None and jam.state.chords and jam.state.lead == "piano"
    assert answer["top_start"] - answer["bar_start"] == pytest.approx(2 * 2.0)
    # the intro is the chords' last bars, without the melody; the top comes after
    plen = len(jam.state.progression())
    assert jam.position(0) == plen - 2 and jam.position(2) == 0 and jam.quiet_until == 2
    assert answer["title"] == T.title(answer["tune"], "en")
    time.sleep(0.2)
    events = sent(skill, "ovos.midi.events")
    played = [e for e in events if any(ev[0] == "note" for ev in e["events"])]
    assert played and all(e.get("duck") is False for e in played)
    # the melody's channel gets the volume too
    assert any(ev[:4] == ["cc", 0, 10, 7] for e in events for ev in e["events"])
    _ask(skill, "ovos.jamband.background.stop", {"finish": False})


def test_background_tune_by_name_or_none(skill):
    assert skill._background_tune("saints", []) == "saints"
    assert skill._background_tune("nope", []) is None and skill._background_tune(None, []) is None
    assert skill._background_tune("any", sorted(T.TUNES)[1:]) == sorted(T.TUNES)[0]


OWN = {"id": "coach:march", "names": ["The coach's march"], "key": "C", "chords": ["I", "V7"],
       "notes": ["C4:1 E4:1 G4:2", "B3:1 D4:1 G4:2"]}


def test_background_plays_a_tune_the_skill_brings(skill):
    answer = _ask(skill, "ovos.jamband.background.start",
                  {"style": "march", "tune": "coach:march", "own": [OWN, {"id": "bad", "key": "C", "notes": "C4:3"}]})
    jam = skill.background["jam"]
    assert answer["tune"] == "coach:march" and jam.state.melody.bars == 2
    assert [c.name for c in jam.state.chords] == ["C", "G7"]
    _ask(skill, "ovos.jamband.background.stop", {"finish": False})
    # a tune that doesn't add up is left out; "any" picks among the skill's own too
    assert skill._background_tune("bad", [], {}) is None
    assert skill._background_tune("any", sorted(T.TUNES), {"coach:march": OWN}) == "coach:march"


def test_the_band_builds_up_in_the_intro(skill):
    parts = ["drums", "bass", "guitar", "piano", "brass"]
    answer = _ask(skill, "ovos.jamband.background.start",
                  {"style": "funk", "parts": parts, "intro": 4, "tune": "saints", "lang": "da-DK"})
    jam = skill.background["jam"]
    assert jam.state.parts == ["drums", "bass"]
    assert [(e["bar"], e["args"]["parts"]) for e in jam.script] == [
        (1, ["drums", "bass", "guitar"]), (2, ["drums", "bass", "guitar", "piano"]), (3, parts)]
    assert answer["tempo"] == 104
    assert answer["top_start"] - answer["bar_start"] == pytest.approx(4 * 4 * 60 / 104)
    time.sleep(0.3)
    assert jam.state.parts[:2] == ["drums", "bass"]
    _ask(skill, "ovos.jamband.background.stop", {"finish": False})
    # all at once when asked
    _ask(skill, "ovos.jamband.background.start", {"parts": parts, "intro": 4, "build": False})
    assert skill.background["jam"].state.parts == parts and not skill.background["jam"].script
    _ask(skill, "ovos.jamband.background.stop", {"finish": False})


def test_background_in_three(skill):
    answer = _ask(skill, "ovos.jamband.background.start", {"style": "waltz", "tempo": 90})
    assert answer["ok"] and answer["beats_per_bar"] == 3 and answer["style"] == "waltz"
    assert _ask(skill, "ovos.jamband.background.status")["beats_per_bar"] == 3
    _ask(skill, "ovos.jamband.background.stop", {"finish": False})


def test_a_dance_style_is_named_in_the_language(skill, monkeypatch):
    from ovos_skill_jamband.styles import STYLES
    assert STYLES["viennese_waltz"].title("da-DK") == "wienervals"
    assert STYLES["viennese_waltz"].title("en-US") == "Viennese waltz"
    skill.handle_jam(Message("", {"utterance": "let's jam a viennese waltz"}))
    name, data = skill.speak_dialog.call_args[0][:2]
    assert name == "start" and data["style"] == "Viennese waltz"
    assert skill.jam.beats_per_bar == 3


def test_what_music_is_this(skill, monkeypatch):
    heard = {"tempo": 92, "beats_per_bar": 3, "key": "D", "minor": False, "swing": 0.0, "style": "waltz",
             "sure": {"tempo": 0.8, "meter": 0.7, "key": 0.6}}
    monkeypatch.setattr(skill, "_listen_to_music", lambda seconds=10.0: dict(heard))
    monkeypatch.setattr(skill, "ask_yes_no", lambda *a, **k: "no")
    skill.handle_what_music(Message("", {"utterance": "what music is this"}))
    name, data = skill.speak_dialog.call_args_list[-1][0][:2]
    assert name == "heard" and data["style"] == "waltz" and data["tempo"] == 92 and data["key"] == "D major"
    assert data["time"] == "3"
    started = []
    monkeypatch.setattr(skill, "ask_yes_no", lambda *a, **k: "yes")
    monkeypatch.setattr(skill, "_play_along", lambda a: started.append(a))
    skill.handle_what_music(Message("", {"utterance": "what music is this"}))
    assert started and started[0]["style"] == "waltz"


def test_play_along_in_the_key_and_tempo_heard(skill, monkeypatch):
    from ovos_skill_jamband import _key
    assert _key({"key": "Am", "minor": True}).name == "Am" and _key({"key": "F#", "minor": False}).name == "F#"
    monkeypatch.setattr(skill, "_listen_to_music", lambda seconds=10.0: {"error": "quiet"})
    said = []
    monkeypatch.setattr(skill, "speak_dialog", lambda name, *a, **k: said.append(name))
    skill.handle_play_along(Message("", {"utterance": "play along with this"}))
    assert said[-1] == "heard_nothing"


def test_instruments_tapped_on_the_screen(skill):
    """gui/web/SYSTEM_image.json: a tapped instrument comes in, or leaves, and is lit at once."""
    skill.handle_jam(MagicMock(data={"utterance": "let's jam"}))
    skill.converse(Message("", {"utterances": ["drums"]}))
    skill.handle_toggle(Message(f"{skill.skill_id}.toggle", {"part": "bass"}))
    band = {b["part"]: b["on"] for b in skill.gui.__setitem__.call_args_list[-1][0][1]}
    assert band["bass"] and band["drums"] and not band["piano"]
    deadline = time.time() + 5
    while "bass" not in skill.jam.state.parts and time.time() < deadline:
        time.sleep(0.05)
    assert "bass" in skill.jam.state.parts
    skill.handle_toggle(Message(f"{skill.skill_id}.toggle", {"part": "drums"}))
    band = {b["part"]: b["on"] for b in skill.gui.__setitem__.call_args_list[-1][0][1]}
    assert not band["drums"] and band["bass"]
    skill.handle_toggle(Message(f"{skill.skill_id}.toggle", {"part": "kazoo"}))   # not an instrument: nothing


def test_the_screen_page_is_packaged():
    import json
    page = json.loads((ROOT / "gui" / "web" / "SYSTEM_image.json").read_text())
    assert page["format"] == "ovos-page/1"
    assert any(c.get("item", {}).get("event") == "toggle" for c in page["children"])
