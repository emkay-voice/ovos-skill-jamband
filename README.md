# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-jamband/main/icon.png' card_color='#ffcc33' width='50' height='50' style='vertical-align:bottom'/> Jam Band

A band you lead with your voice. Ask for drums, and the drums start. Ask for
a bass, and it comes in on the next bar. Ask for the whole band, and you get
the whole orchestra. Emkay comments as it goes, then listens again.

```
"let's jam"                     "Let's jam! A swing in F major. What do we start with? Drums?"
"drums"                         the drums start - "Yeah! That's good."
"and now a bass"                "Ohhh, listen to that bass!"
"the whole band"                "And now... the whole orchestra!"
"faster" / "slower" / "tempo 120"
"make it reggae" / "in G minor"
"no more piano"
"let's finish"                  one big last chord - "Thank you, thank you!"
"stop"                          stops at once

"lad os jamme en blues i e"     (Danish)
"sæt bassen ind", "hele bandet", "hurtigere", "lad os slutte"
```

You can also say it all at once: "jam a funk in E minor with drums and
bass", or "jam a blues at 100".

It listens, too: "what music is this?" - put some music on, and it listens for ten seconds and says
what it sounds like: the style, the key, the tempo and whether it is counted in three or four ("That
sounds like a waltz in D major, about 92 beats a minute, counted in three"). "Shall I play along?" - and
the band joins in, in that style, key and tempo. "Play along with this" does both at once. It is a
guess from the sound, and said as one.

It plays for dancing too: "a waltz", "a Viennese waltz", "a polka", "a
cha-cha", "salsa", "a rumba", "country", "a quadrille" - in their own time
(a waltz in 3/4, a polka in 2/4) and over any tune: "a waltz over Ode to Joy".

### Moments

```
"a sax solo" / "a solo"         an instrument improvises for a round of the chords
"a drum solo"                   the drummer's turn
"a break"                       everyone hits the one, then silence - and back in
"from the top"                  the chords start again
"an intro"                      the last bars lead in, then the top
```

### Your melody

```
"here's my melody"              "Let me hear it!" - hum it, sing it, whistle it,
                                or play it on a MIDI keyboard
"the notes are C D E C"         or "do re mi do", in your language's note names
"the melody on sax"             who plays it
```

Emkay works out the notes, the key they are in, and chords that suit them,
and the band plays your melody with you. A hummed tune is followed by its
pitch, cut into notes, put in tune (the key it is in, however you hum) and
put in time (the jam's tempo, or the one you hummed at).

### Tunes everybody knows

```
"jam a reggae over Frère Jacques"
"a bossa over Ode to Joy"       "now Jingle Bells"
"a polka over Frère Jacques"    "a waltz over Daisy Bell"
"what tunes do you know?"
```

The library has tunes that are free to use: traditional songs and nursery
rhymes, and themes by composers who died long ago (Beethoven, Mozart,
Grieg ...). Each has its name in every language, so "Mester Jakob", "Bruder
Jakob" and "Fra Martino" all find Frère Jacques. Some are in three: Amazing
Grace, Silent Night, Greensleeves, Scarborough Fair, Happy Birthday - a band
playing them in four squeezes them to fit, and the other way round. With
[ovos-skill-karaoke](https://github.com/emkay-voice/ovos-skill-karaoke)
installed, its songbook comes too: "a tango over Hey Emkay".

### Let Emkay lead

```
"help me make a jam"            Emkay asks: which style? which key? - starts
                                the drums and offers the bass, the piano ...
                                one by one ("yes" / "no")
"surprise me"                   Emkay's own jam: a tune from the library, a
                                style, an intro, the tune, solos, a break,
                                maybe a key change, and the ending
"surprise me with tango"
```

Say anything while Emkay's own jam plays and it is yours to change.

### Saving

```
"let's finish"                  ... "Shall I save that jam?" - "yes" - "Friday blues"
"save it as Friday blues"       while it plays
"play my jam Friday blues"      played as it was; say something, and it's yours again
"what jams do I have?"
"delete the jam Friday blues"
```

A saved jam is everything that happened, bar by bar, so it plays back
exactly - and when you change it halfway and save it again, you have edited
it. Each saved jam is also written as a Standard MIDI File next to it, to
open in any music program (or play with ovos-phal-plugin-midi). A few jams
come with the skill: Coffee blues, Emkay's Swing, Kitchen tango, Funky Mozart
and Reggae Jacques.

It speaks every language Emkay does: English, Danish, German, Spanish,
French, Italian, Dutch, Portuguese (Portugal and Brazil), Catalan, Basque,
Galician, Swedish and Norwegian Bokmål. It understands keys as letters (D, F
sharp, B flat; and Danish and German H, B, Fis, Es, Swedish and Norwegian Fiss,
Ess) or as solfège (re, si bemol), with major and minor.

[![Build](https://github.com/emkay-voice/ovos-skill-jamband/actions/workflows/publish.yml/badge.svg)](https://github.com/emkay-voice/ovos-skill-jamband/actions/workflows/publish.yml)
[![PyPI version](https://img.shields.io/pypi/v/ovos-skill-jamband.svg)](https://pypi.org/project/ovos-skill-jamband/)

## The styles

| Style | The groove | Key, tempo, time |
|---|---|---|
| swing | ride cymbal, walking bass, Charleston piano, sax and brass punches | F, 140, 4/4 |
| blues | 12-bar shuffle, boogie bass, organ | E, 92, 4/4 |
| rock | eighth-note bass, power chords | A, 120, 4/4 |
| pop | I-V-vi-IV, piano on every beat | C, 104, 4/4 |
| funk | sixteenths, slap bass, muted guitar scratch, horn stabs | E minor, 104, 4/4 |
| disco | four on the floor, octave bass, strings | A minor, 120, 4/4 |
| reggae | one drop, the skank on 2 and 4, organ bubble | G, 76, 4/4 |
| bossa | rim-click pattern, nylon guitar, Rhodes | C, 128, 4/4 |
| tango | the bandoneon marking every beat, then the 3-3-2, the bass dragging into 3 | D minor, 112, 4/4 |
| march | the old gymnastics piano on the radio: oom on 1 and 3, the chord on 2 and 4, a little run into each round | C, 120, 4/4 |
| waltz | oom-pah-pah: the bass on 1, piano on 2 and 3, brushes; the strings carry the tune | F, 90, 3/4 |
| Viennese waltz | the same, fast and turning, with a triangle and horns | D, 174, 3/4 |
| polka | the tuba on 1 and 2, the accordion on the off-beats, a trumpet and a clarinet | B flat, 120, 2/4 |
| cha-cha | cowbell, güiro and congas, the "cha-cha-cha" on 4-and-1 in the bass, a flute | A minor, 120, 4/4 |
| salsa | the 3-2 son clave, the tumbao bass anticipating the next chord, piano montuno, trumpets | G, 180, 4/4 |
| rumba | slow and soft: maracas, clave, bongos, nylon guitar | D minor, 104, 4/4 |
| country | the two-step: train beat, the bass walking between root and fifth, steel guitar on 2 and 4, a fiddle | G, 168, 4/4 |
| quadrille | the lanciers and the old ballroom figures: light 2/4, the strings and a flute, eight-bar phrases | D, 116, 2/4 |

Every part has its own groove in every style: drums, bass, piano, guitar,
organ, strings, brass, sax and bandoneon. "The whole band" brings in the
style's own band, part by part. A key you ask for stays when you change the
style. The style's default key changes it only if you never chose one.

The screen shows the chord now, big, the next ones, and who is playing -
and who solos, a break, and the melody. On a screen drawn by
[ovos-gui-web](https://github.com/emkay-voice/ovos-gui-web) (as in Emkay) the
instruments are buttons: tap one to bring it in, tap it again and it leaves,
from the next bar (`gui/web/SYSTEM_image.json`). Other GUIs show the same as a
picture.

## The band behind it

The music is played by [ovos-phal-plugin-midi](https://github.com/emkay-voice/ovos-phal-plugin-midi),
the device's MIDI instrument. It is installed with the skill and runs in
OVOS' PHAL service, so restart OpenVoiceOS once after installing. Emkay
starts it by itself. Until it runs, the skill says its band isn't ready.

The jam sends the plugin the next bar while this one plays. When you change
something, the bar already sent is taken back (`ovos.midi.cancel`) and sent
again, changed. That is why a change is heard on the next bar line and the
music never stops. While OVOS speaks or listens, the plugin turns the music
down.

How it sounds is up to the plugin. Its own synth needs nothing. With
FluidSynth and a SoundFont it plays real instrument samples. It can also play
a real instrument plugged into the device. See its README.

To hear a hummed melody the skill uses the listener's recording mode
(`recognizer_loop:state.set` "recording", as ovos-dinkum-listener has it;
Emkay does the same): the band holds still, the microphone records until you
stop, and the skill reads the recording. Keys played on a MIDI keyboard come
from the plugin (`ovos.midi.input`).

While the jam plays, what you say goes to it first (OVOS' converse). After
Emkay answers, it listens again, so you can keep leading the band without
the wake word. Anything that isn't for the band ("what's the weather?") is
left for the rest of OVOS.

## In the control panel

With [ovos-control-panel](https://github.com/OpenVoiceOS/ovos-control-panel) on the device, the skill has
its own page, **Jam band**, under **Music**. It is described in `controlpanel.json` (strings in
`locale/<lang>/controlpanel.json`), and the panel draws it; no code of the skill runs in the panel.
There you can:

- see your saved jams, and the ones that come with the skill, with their style, key, tempo and length,
- play one on the device, and stop it,
- give one of yours another name (the one you say to hear it again),
- download any of them as a MIDI file, to take to another program,
- delete one of yours (the ones that come with the skill stay).

Deleting needs the panel's access token.

### The messages behind it

| Message | Data | Answer (`<message>.response`) |
|---|---|---|
| `ovos.jamband.jams.list` | | `jams` (id, name in the device's language, bundled, saved, bars, style, key, tempo; yours newest first), `playing` |
| `ovos.jamband.jams.rename` | `id`, `name` | as `list`, or `error` (`taken`, `not yours`) |
| `ovos.jamband.jams.delete` | `id` | as `list`, or `error` |
| `ovos.jamband.jams.midi` | `id` | `name`, `midi` (a Standard MIDI File, base64) |
| `ovos.jamband.jams.play` | `id` | `playing` (the name); the jam starts once Emkay has said so |
| `ovos.jamband.stop` | | as `list` |

The skill's own jams have ids that start with `skill:`.

## Background music for other skills

Another skill can have the band play quietly under what it does – a workout
that counts in time with the music, a game, a story. It is a groove with no
voice, no screen and no conversation of its own: what you say still goes to
that skill. It gives way when you start a jam of your own, and while OVOS
speaks the MIDI plugin turns it down as usual.

| Message | Data | Answer (`<message>.response`) |
|---|---|---|
| `ovos.jamband.background.start` | `style`, `tempo`, `parts` (default: the style's band), `volume` (0–1, default 0.45); optionally `tune` (a tune of the library, or `any` for one at random – the band plays its melody, so the music differs each time within the style), `not` (tunes to leave out), `own` (tunes the skill brings itself, as a tune file holds them, each with an `id`: `tune` may name one, and `any` picks among them too – a workout's own themes), `intro` (bars of lead-in before the top: the chords' last bars, no melody yet; the band builds up in it, the parts coming in one after another in the order given, all by the top, unless `build` is `false`), `lang` (to name the tune in), `steady` (`true`: not turned down while OVOS speaks – needs ovos-phal-plugin-midi 0.3.0) | `ok`, and the beat grid: `bar_start` (the wall time, `time.time()`, at which bar 0 starts), `top_start` (when the intro is over), `tempo`, `beats_per_bar` – plus `style`, `key`, `parts`, `tune`, `title` (its name in `lang`), `for`. Or `error`: `busy` (a jam is playing) or `no_midi` |
| `ovos.jamband.background.stop` | `finish` (default true: a last chord on the next bar line) | `ok` |
| `ovos.jamband.background.volume` | `volume` (0–1) | as `status`, with `volume` |
| `ovos.jamband.background.tempo` | `tempo` | faster or slower from the next bar line, without a stop: as `status` – the new grid – with `change_bar` and `change_start`, the bar the new tempo begins on and when |
| `ovos.jamband.background.status` | | as `start`, or `playing: false` |
| `ovos.jamband.analyse` | `seconds` (10) | listens to the music in the room: `tempo`, `beats_per_bar` (3 or 4), `key` ("Am"), `minor`, `swing`, `style` (a guess, one of the styles), `sure` per part (0-1) - or `error` |

Bar *n* starts at `bar_start + n × beats_per_bar × 60 / tempo`, so a skill can
put what it says on the beat. `beats_per_bar` is the style's: 3 for the
waltzes, 2 for the polka and the quadrille, else 4 - count "one, two, three"
on the bar. After a tempo change that holds from `change_bar` on (`bar_start` is
moved so it does). [ovos-skill-dance-teacher](https://github.com/emkay-voice/ovos-skill-dance-teacher)
dances to it. [ovos-skill-exercise-coach](https://github.com/emkay-voice/ovos-skill-exercise-coach)
counts its exercises this way.

## Time to think

The questions are answered without the
wake word (`answer_seconds`, 30 seconds) – the listener's hybrid mode, through [ovos-patient-listening](https://github.com/emkay-voice/ovos-patient-listening) – but never while the music plays; then the wake word is the way in.

## Install
```bash
pip install ovos-skill-jamband
```

## Development

See [DEVELOPMENT.md](https://github.com/emkay-voice/ovos-skill-jamband/blob/main/DEVELOPMENT.md).

## Category
**Entertainment**

## Tags
#music #jam #band #midi #melody #fun #dance

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-jamband/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
