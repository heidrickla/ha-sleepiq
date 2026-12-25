# Massage behavior and measurements

Measured on a SelectComfort i8 on a FlexFit foundation.

## Verified on hardware

| Test | Result |
| --- | --- |
| Motor speed write and readback | **pass** - setting foot speed to `low` reads back `low` from the bed |
| Mode cancels speed | **pass** - selecting a mode drove foot speed to `off` |
| All four motors, both sides, HIGH | **pass** - confirmed by the bed's occupants |
| Sleeper-to-side mapping | **pass** - left and right resolve to the correct sleepers |
| Wave mode engages | **fails** - see below |
| Timer holds its value | **expires when idle** - see below |

## Known limitations

### The timer expires if massage is not started

`massageTimer` is exposed as a `number`, but it behaves as an armed countdown rather than a stored preference. Measured on hardware:

| Action | Left | Right |
| --- | --- | --- |
| baseline | 0.0 | 0.0 |
| set left = 7 | **7.0** | 0.0 |
| +45 s, no motors started | **0.0** | 0.0 |
| set right = 12 | 0.0 | **12.0** |
| right speed -> low | 0.0 | **12.0** |

The timers are per-side and independent. Setting one never moves the other, so the value on one side tells you nothing about the other. There is no shared bed-wide timer to read.

An idle timer clears itself. Left was set to 7 and read back 7, then fell to 0 within 45 seconds with no motors running. The right side, which had a motor started while its timer was set, held its value. A speed write does not disturb the timer, as the fourth and fifth rows show. The consistent reading is that the bed arms the timer and drops it if a massage does not begin, within 45 seconds on the left side above.

So: set the timer, then start the massage promptly. Setting a timer and walking away leaves nothing armed.

The maximum of 60 minutes is what the vendor app and the physical remotes offer. It corroborates the countdown reading: a capture of a running massage reported `massageTimer` 57, which is 57 minutes left of a 60 minute run.

Why a pattern write carries no `massageTimer`: the app's massage screen gives Full Body its own Start Timer, separate from the Foot/Head one, so `massageTimer` sent with a pattern probably arms the wrong timer and leaves the pattern with none, which matches the observed behavior of it running briefly then stopping.

### The full-body patterns cannot be set from Home Assistant

Foot and head speed control works. The Full Body patterns, Smooth, Revitalize and Wave, can be read but not written.

The read side is correct. Confirmed on hardware: setting Smooth for 1 hour from the vendor phone app showed up in Home Assistant within one poll as `mode=soothe`, `timer=60.0`, counting down to 58 a couple of minutes later. So `waveMode 1 = Smooth`, the timer is in minutes, and 60 is the maximum.

On naming: the app's Full Body row is `Off / Smooth / Revitalize / Wave`; the library enum is `OFF=0 / SOOTHE=1 / REVITILIZE=2 / WAVE=3`, the same order, so `SOOTHE` is Smooth. The translations use the app's wording; the option keys keep the library's spelling.

The write starts the pattern but it does not sustain. The request is not rejected. The bed's owner watched the mattress and reported that the side did turn on for a while during a test that Home Assistant had recorded as a total failure. The pattern starts, runs briefly, and stops, and because `waveMode` reads back `0` once it has stopped, the API view alone made it look like nothing had happened.

Three request shapes have been tried, all on an idle side:

| Sent | Result |
| --- | --- |
| `massageWaveMode` + all five fields (`set_foundation_massage()`) | starts, stops |
| `waveMode` + `massageTimer` | starts, stops |
| `waveMode` alone | starts, stops |

A pattern set from the vendor phone app persists, so the correct request differs from all three above.

One hypothesis, from the app's own UI: the massage screen gives Full Body its own Start Timer, separate from the Foot/Head one. A pattern may need that timer armed through a different field or endpoint, and without it the foundation runs a brief burst and stops.

Writes use the app's partial-payload dialect rather than the library's all-five-fields call: `{"footMassageMotor": N, "headMassageMotor": N, "massageTimer": N, "side": "R"}`, matching what the app was observed sending.

### Other limitations

- This is a copy of core's `sleepiq`. When Home Assistant updates its copy, this one does not follow until it is resynced (see below).
- One read the cloud refuses marks every entity of that poll unavailable until the next successful one. A read that times out does so on the third poll in a row; until then the entities keep their last values.
- A bed is followed by the account's list, not by anything the bed itself announces, so a bed that the cloud stops listing while it is still yours, during an outage that answers with a short list rather than an error, would be removed. An empty list is ignored, a short one is not.
