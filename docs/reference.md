# SleepIQ features and entities

## Supported devices

- Any SleepNumber bed registered to a SleepIQ account, through the SleepNumber cloud. Every bed on the account is set up under one entry; each bed is one device in Home Assistant.
- Massage entities appear only for a bed whose FlexFit foundation reports the massage board: `hasMassageAndLight`, which the library derives from bit 1 of `fsBoardFeatures`. A bed without the board gets the core entities and no dead massage controls.
- Verified on hardware: a SelectComfort i8 on a FlexFit foundation (`fsBoardFeatures = 7`) running Home Assistant 2026.8.2. Eight massage entities were created, four per side, and the integration loaded with no errors.
- Climate360 and other Fuzion generation beds: the library drives them and the core entities apply. The massage controls are built against the FlexFit foundation above.

## Supported functions

Every entity below is created and enabled by default. Each bed is one device, and an entity's full name begins with the device name, which is the bed's name in the SleepIQ app, so the tables show the part that follows it.

Per sleeper, from core:

| Entity | Platform | What it is |
| --- | --- | --- |
| `{bed} {sleeper} is in bed` | `binary_sensor` | Occupancy from the bed's pressure sensor |
| `{bed} {sleeper} pressure` | `sensor` | Raw air pressure reading, SleepNumber's own units |
| `{bed} {sleeper} SleepNumber` | `sensor` | Current firmness setting |
| `{bed} {sleeper} firmness` | `number` | Firmness, 5 to 100 in steps of 5 |
| `{bed} {sleeper} sleep score` | `sensor` | Last night's SleepIQ score |
| `{bed} {sleeper} sleep duration` | `sensor` | Last night's time in bed, hours |
| `{bed} {sleeper} average heart rate` | `sensor` | Last night's average heart rate |
| `{bed} {sleeper} average respiratory rate` | `sensor` | Last night's average breathing rate |
| `{bed} {sleeper} heart rate variability` | `sensor` | Last night's HRV, milliseconds |
| `{bed} {sleeper} foot warmer` | `select` | Foot warming: off, low, medium, high (beds with foot warming) |
| `{bed} {sleeper} foot warming timer` | `number` | Foot warming run time, 30 to 360 minutes |
| `{bed} {sleeper} core climate` | `select` | Climate360 heating and cooling levels (beds with core climate) |
| `{bed} {sleeper} core climate timer` | `number` | Core climate run time, 0 to 600 minutes |

The last four are hardware fitted per side of the bed, named after whoever sleeps on that side. Core keys the foot warmer and core climate selects on the sleeper, and a side with nobody registered on it falls back to the first sleeper: on a bed with one registered sleeper both sides then ask for the same unique id and Home Assistant keeps only the first entity. Here they are keyed on the bed and the physical side, like the two timer numbers beside them, so the bed gets both.

Per bed, from core:

| Entity | Platform | What it is |
| --- | --- | --- |
| `{bed} {Left/Right} {head/foot} position` | `number` | Actuator position, 0 to 100 (beds with an adjustable foundation) |
| `{bed} {Left/Right} foundation preset` | `select` | Favorite, Read, Watch TV, Flat, Zero G, Snore |
| `{bed} Light {n}` | `light` | Under-bed light or night stand outlet |
| `{bed} Pause mode` | `switch` | Privacy mode: stops the bed reporting sleep data |
| `{bed} Calibrate` | `button` | Re-baseline the pressure sensors. Filed under Configuration on the device page, because it sets the bed up rather than operating it. Only an administrator can press it |
| `{bed} Stop pump` | `button` | Stop a firmness adjustment in progress |

A foundation that reports no side names its positions and its preset without one: `{bed} Head position`, `{bed} Foundation preset`.

Per side, added by this repository, for beds whose foundation reports the massage board:

| Entity | Platform | Values |
| --- | --- | --- |
| `{bed} {sleeper} massage mode` | `select` | `off`, `soothe` (shown as Smooth), `revitilize` (shown as Revitalize), `wave` |
| `{bed} {sleeper} foot massage speed` | `select` | `off`, `low`, `medium`, `high` |
| `{bed} {sleeper} head massage speed` | `select` | `off`, `low`, `medium`, `high` |
| `{bed} {sleeper} massage timer` | `number` | 0 to 60 minutes |

The option keys are the library's enum names, spelling included: an automation must send `revitilize`, not `revitalize`. The labels shown in the UI are the vendor app's own: Smooth, Revitalize, Wave.

The massage entities are named by sleeper rather than by physical side, so the mode entity for the right-hand sleeper reads "Alex massage mode" and not "Right massage mode". That matches how core names the other per-sleeper comfort hardware, the foot warmer and core climate. A side with no sleeper on the account is named by position. Under the hood each entity is keyed on the bed and the physical side, so a bed with one sleeper still gets two independent sets of controls.

There are no actions (services), triggers or conditions; every function is an entity.

## Data updates

Everything comes from the SleepNumber cloud; the bed itself is never contacted directly, so nothing on your network needs configuring.

| Data | Interval |
| --- | --- |
| The account's list of beds | every 60 seconds |
| Presence, pressure, firmness, foundation positions, presets, lights, massage state | every 60 seconds |
| Pause mode | every 5 minutes |
| Sleep score, duration, heart rate, respiratory rate, HRV | every hour |

A write (firmness, position, massage, light) is sent immediately and the entity shows the new value straight away. The massage entities then request a refresh, so what you see a moment later is what the bed reports, not what was asked for. The cloud's own view of the bed can lag a few seconds behind the remote or the app.

Beds added or removed on the account are followed. The 60 second poll reads the account's bed list; when it differs, the account is read again in full, a new bed gets its device and its entities, and a bed that has left loses its device and everything under it. No reload, no restart. A bed list that comes back empty is treated as a cloud hiccup and changes nothing.

## How the massage controls behave

### Mode and speed are mutually exclusive

This is an API rule, not a UI choice. `set_foundation_massage()` forces both motor speeds to OFF whenever a wave mode is set, and the vendor app's massage screen says the same: "Adjust either foot and head or full body massage". So:

- Selecting a mode other than off drives both speed entities to off.
- Selecting a non-off speed drives the mode entity to off.

If they did not, the UI would show a state the bed is not in.

### A speed write with no timer set sends 60 minutes

Selecting a speed with no timer set sends `massageTimer: 60`, the maximum the vendor app and the physical remotes offer. It covers the expiry behaviour below: the bed drops an idle timer, so a speed started without one has nothing scheduled to stop it.

A mode write sends `waveMode` on its own and no timer. Nothing schedules the end of a pattern from Home Assistant; see the full-body limitation below.

An explicitly set timer is never overridden. The logic is `self.timer or MASSAGE_DEFAULT_TIMER`, matching how core defaults comparable hardware (`timer = self.foot_warmer.timer or 120`). Set 20 minutes and you get 20; set nothing and you get 60.

The 60 minute ceiling also corroborates the countdown reading: a capture of a running massage reported `massageTimer: 57`, which is what 57 minutes remaining of a 60 minute run looks like.

Measurements taken on hardware, the timer behaviour and the details of the full-body patterns are in [docs/massage-behavior.md](massage-behavior.md).

## Automation examples

The [quickstart](../README.md#example) shows how to start a timed foot massage. The example below stops both motors when the sleeper leaves the bed.

Stop the massage when the sleeper leaves the bed:

```yaml
automation:
  - alias: Massage off when out of bed
    triggers:
      - trigger: state
        entity_id: binary_sensor.bedroom_alex_is_in_bed
        to: "off"
        for: "00:02:00"
    actions:
      - action: select.select_option
        target:
          entity_id:
            - select.bedroom_alex_foot_massage_speed
            - select.bedroom_alex_head_massage_speed
        data:
          option: "off"
```

Entity ids follow the bed's name and the sleeper's first name; take the exact ids from Settings > Devices & services > SleepIQ (with massage) > the bed.
