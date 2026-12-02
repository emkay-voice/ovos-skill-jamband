import time

from ovos_skill_jamband.jam import Jam
from ovos_skill_jamband.music import Key
from ovos_skill_jamband.styles import CHANNEL, STYLES, BarContext, bar_notes


class Bus:
    def __init__(self):
        self.sent = []

    def __call__(self, t, d):
        self.sent.append((t, d))

    def of(self, t):
        return [d for k, d in self.sent if k == t]


def test_every_style_and_part_plays_in_time():
    for name, style in STYLES.items():
        key = style.key
        prog = [key.chord(d) for d in style.progression]
        for part in CHANNEL:
            ctx = BarContext(prog[0], prog[1], key, 0, False, {part}, {})
            notes = bar_notes(style, part, ctx)
            assert notes, (name, part)
            for kind, beat, ch, pitch, vel, beats in notes:
                assert kind == "note" and 0 <= beat < style.meter and ch == CHANNEL[part]
                assert 0 <= pitch < 128 and 0 < vel <= 127 and beat + beats <= style.meter + 1e-9, (name, part)


def test_a_bar_ahead_and_changes_on_the_next_bar():
    bus = Bus()
    jam = Jam(bus, "jam", latency=0.05)
    jam.change(style=STYLES["rock"], tempo=200)              # 1.2 s bars
    jam.start()
    jam.add("drums")
    time.sleep(0.3)
    first = bus.of("ovos.midi.events")
    assert first and all(e[2] == 9 for d in first for e in d["events"] if e[0] == "note")
    starts = sorted({d["at"] for d in first})
    assert len(starts) == 2 and abs(starts[1] - starts[0] - jam.bar_seconds) < 1e-6    # this bar and the next
    jam.add("bass")                                          # cancel what was sent, send it again
    time.sleep(0.2)
    assert bus.of("ovos.midi.cancel")
    last = bus.of("ovos.midi.events")[-1]
    assert any(e[2] == CHANNEL["bass"] for e in last["events"] if e[0] == "note")
    jam.stop()
    assert bus.of("ovos.midi.stop") == [{"source": "jam"}]


def test_key_and_style_and_tempo():
    jam = Jam(Bus(), "jam")
    jam.change(style=STYLES["blues"])
    assert jam.state.key == STYLES["blues"].key and jam.state.tempo == STYLES["blues"].tempo
    jam.change(key=Key(7))
    jam.change(style=STYLES["reggae"])                       # a key you asked for stays
    assert jam.state.key == Key(7) and jam.state.tempo == STYLES["reggae"].tempo
    jam.change(tempo=999)
    assert jam.state.tempo == 220


def test_the_end_is_one_big_chord():
    bus = Bus()
    jam = Jam(bus, "jam", latency=0.05)
    jam.change(style=STYLES["swing"], tempo=200, parts=["drums", "bass", "piano"])
    jam.start()
    time.sleep(0.1)
    jam.finish()
    time.sleep(0.3)
    last = bus.of("ovos.midi.events")[-1]["events"]
    assert {e[1] for e in last} == {0} and any(e[3] == 49 for e in last)     # all at once, with a crash
    assert not jam.running


def test_a_waltz_counts_three_and_a_polka_two():
    for name, beats in (("waltz", 3), ("viennese_waltz", 3), ("polka", 2), ("quadrille", 2), ("chacha", 4)):
        jam = Jam(Bus(), "jam")
        jam.change(style=STYLES[name], parts=list(STYLES[name].band))
        assert jam.beats_per_bar == beats and abs(jam.bar_seconds - beats * 60 / jam.state.tempo) < 1e-9
        beat = 60 / jam.state.tempo
        for bar in range(8):
            for e in jam.bar_events(bar):
                if e[0] == "note":
                    assert 0 <= e[1] < beats * beat, (name, bar, e)


def test_a_waltz_over_a_tune_in_four_and_a_polka_too():
    from ovos_skill_jamband import tunes as T
    from ovos_skill_jamband.compose import chords_for
    mel, key = T.melody("ode_to_joy"), T.key("ode_to_joy")
    chords = chords_for("ode_to_joy", mel, key, "waltz")
    jam = Jam(Bus(), "jam")
    jam.change(style=STYLES["waltz"], melody=mel, key=key, chords=chords, parts=["piano", "bass"])
    tune = jam.state.tune()
    assert tune.meter == 3 and tune.bars == mel.bars and len(jam.state.progression()) == mel.bars
    for bar in range(tune.bars):
        assert all(0 <= b < 3 and b + d <= 3 + 1e-9 for b, _, d in tune.in_bar(bar))
    assert [p for _, p, _ in tune.notes] == mel.pitches()                 # the same tune
    jam.change(style=STYLES["polka"])
    tune = jam.state.tune()
    assert tune.meter == 2 and tune.bars == 2 * mel.bars
    prog = jam.state.progression()
    assert len(prog) == 2 * len(chords) and prog[0] == prog[1] == chords[0]
    lead = [e for e in jam.bar_events(0) + jam.bar_events(1) if e[0] == "note" and e[2] == 10]
    assert lead                                                           # the melody plays


def test_a_tune_in_three_in_a_style_in_four():
    from ovos_skill_jamband import tunes as T
    mel = T.melody("augustin")
    assert mel.meter == 3 and mel.bars == 8
    four = mel.in_meter(4)
    assert four.meter == 4 and four.bars == 8
    back = four.in_meter(3).notes
    assert [p for _, p, _ in back] == mel.pitches()
    assert all(abs(a[0] - b[0]) < 1e-3 and abs(a[2] - b[2]) < 1e-3 for a, b in zip(back, mel.notes))
    jam = Jam(Bus(), "jam")
    jam.change(style=STYLES["swing"], melody=mel, key=T.key("augustin"),
               chords=[T.key("augustin").chord(d) for d in T.TUNES["augustin"]["chords"]])
    assert len(jam.state.progression()) == 8 and jam.state.tune().meter == 4


def test_a_solo_and_a_break_in_three():
    jam = Jam(Bus(), "jam")
    jam.change(style=STYLES["waltz"], parts=["piano", "bass", "drums"])
    jam.solo_for("strings", 4)
    beat = 60 / jam.state.tempo
    for bar in range(4):
        assert all(e[1] < 3 * beat for e in jam.bar_events(bar) if e[0] == "note")
    jam.solo_for("drums", 2)
    assert all(e[1] < 3 * beat for e in jam.bar_events(jam.bar) if e[0] == "note")
    jam.brk()
    assert all(e[1] < 3 * beat for e in jam.bar_events(jam.break_bar) if e[0] == "note")
