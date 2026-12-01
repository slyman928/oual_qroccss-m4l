# oual_qroccss for Max for Live

A Max for Live instrument port of **oual_qroccss** by **[Philip Meyer](https://github.com/pdmeyer)** (Update 1, 2024). His version is based on an anonymous original from 2007.

All the sound design, the oval display and the JS UI framework are Philip's work. Get his original Max patch, and his tutorial, from [pdmeyer/philip-meyer-max-tutorials › patchers/opn-oval](https://github.com/pdmeyer/philip-meyer-max-tutorials/tree/main/patchers/opn-oval). This port adds the Live integration: a MIDI mode, drag-and-drop samples, a device-view layout, and settings that are saved with your set.

## Download
Download **[`oual_qroccss.amxd`](oual_qroccss.amxd)** and drop it on a MIDI track. Requires Ableton Live 12 with Max for Live, which bundles Max 9.1 or newer.

## Using it
- **Load sounds:** select a letter, then drag an audio file onto the waveform. You can drag from Live's browser, from a clip or from Explorer/Finder. Each letter (q–p) keeps its own file, and the files are saved with the set. Use *Collect All and Save* when you share a set.
- **Mode: Toggle** is the original behaviour. Click a letter to start or stop its loop, or shift-click it to only select it. The q–p keys also toggle while the Window popout is the front window. They are ignored the rest of the time, so typing elsewhere in Live won't trigger them.
- **Mode: MIDI:** notes C1–A1 play q–p (C1 = q, C#1 = w, ...). A loop plays while its note is held. Note-on restarts the loop, and velocity sets the level. Clicking a letter only selects it, which shows its waveform and controls. The q–p hotkeys are off in this mode, so Live's computer MIDI keyboard can use them.
- **The oval:** drag a letter left or right to pan it, and up or down to change its level.
- **Waveform:** drag across the waveform to set the selected letter's loop region.
- **Page FX / Envelope:** these are the selected letter's effects (SRR, Drive, AM, Crush, Rand Pos, Transpose) and its volume envelope.
- **Presets:**
  - Click a slot to recall it.
  - Shift-click a slot to store into it.
  - Shift-alt-click a slot to delete it.

  Presets store each letter's on/off state, FX, loop region, oval position and envelope. They don't store the audio files or the Mode. Presets are saved with the Live set and with a saved device preset (.adv).
- **Window:** opens Philip's original large layout in its own window. It stays in sync with the device view.

Hover over any control to see what it does in Live's Info View.

## Rebuilding
The device is generated from Philip's untouched patch files in [`original/`](original). They are taken from commit `638c75f` of his repository.

```
python build_device.py                     # writes oual_qroccss.amxd
python tools/validate.py oual_qroccss.amxd # checks patch cords, sends/receives and parameter names
```

## Licence
Philip Meyer's original is MIT-licensed; see [`LICENSE-original.txt`](LICENSE-original.txt). This port is released under the same licence.
