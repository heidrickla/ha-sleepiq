# SleepIQ (with massage)

Home Assistant's built-in `sleepiq` integration exposes firmness, head and foot position, foundation presets, under-bed lights, pause mode and the sleep sensors of a SleepNumber bed, but no massage. This custom component adds it: per side, the full-body pattern, the head and foot motor speeds and the massage timer, read back from the bed rather than assumed.

The domain is `sleepiq_massage`. It is a copy of the core integration with massage support layered on, under its own domain, so it installs beside core's `sleepiq` rather than replacing it. Everything core does, this does too; the massage entities are the addition.

## Screenshots

![The SleepIQ (with massage) setup screen asking for the account login](docs/images/setup.png)

Setup asks for the SleepIQ account's username and password.

## Requirements

| | |
|---|---|
| Home Assistant | 2026.8.0 or newer |
| HACS | for the one-click install; a manual copy works without it |
| Account | a SleepIQ account with a SleepNumber bed registered to it; the integration talks to the SleepNumber cloud, not to the bed |

## Installation

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=heidrickla&repository=ha-sleepiq&category=integration)

1. Press the button above, confirm adding the repository, then Download in HACS, and restart Home Assistant when it asks.
2. Press this button to start the setup, or take the SleepIQ (with massage) card under Discovered if Home Assistant has already seen your bed:

[![Open your Home Assistant instance and start setting up SleepIQ (with massage).](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=sleepiq_massage)

The setup has one screen, sometimes two:

1. Sign in: the email address and password of your SleepIQ app account, then Submit. One entry covers every bed on the account.
2. Only when Home Assistant's built-in SleepIQ is already signed in to the same account: a screen says both will create entities for each bed and where to delete the built-in entry to keep one set. Submit.

Without the buttons: HACS, the three-dot menu, Custom repositories, add `https://github.com/heidrickla/ha-sleepiq` as an Integration, download SleepIQ (with massage) and restart; then Settings, Devices & services, Add integration, SleepIQ (with massage). Manual install: copy `custom_components/sleepiq_massage/` into your configuration's `custom_components/` folder and restart.

This is a HACS custom repository, not part of the HACS default list: it copies core's `sleepiq`, so it stays a custom repository until massage reaches `asyncsleepiq` and core (see Upstreaming). The first button adds it to HACS for you.

Either way Home Assistant logs that it found a custom integration `sleepiq_massage` which it has not tested. That is expected of any custom integration.

`hacs.json` sets no `country`. That key filters the store listing to the countries it names, hiding the repository from everyone else. The SleepIQ cloud is one global endpoint with no regional variant, and neither this integration nor `asyncsleepiq` reads a country, so a bed works wherever it is. Sleep Number's retail footprint is a purchase constraint, not an operating one.

### Installation parameters

| Field | Required | What to enter |
| --- | --- | --- |
| Username | yes | The email address you sign in to the SleepIQ app with. One entry covers every bed on the account. |
| Password | yes | The password for that account. It is stored in the config entry and never shown again. |

### Discovery

A SleepNumber bed on the same network is picked up by Home Assistant's DHCP watcher. Core's `sleepiq` claims the same MAC prefix `64DBA0*` and Home Assistant appends a custom integration's matchers to core's list instead of replacing them, so one bed raises two cards: SleepIQ and SleepIQ (with massage). Take the second. Core's card stays in the discovered list until it is set up or ignored, and setting it up gives a second set of entities for the same bed. Core raises its card only while core has no config entry of its own, so a user who already runs core's `sleepiq` sees one card, this one.

The bed announces nothing about which SleepIQ account owns it, and this integration talks to the cloud rather than to the bed, so the card opens the same sign-in screen, followed by the same note when core is already signed in to the account. When this integration already has an entry its card is not raised again: one entry covers every bed on the account. A second bed, or the same bed on a new DHCP lease, does not raise a second card either. An entry of core's does not suppress this card, and this one does not suppress core's.

### Configuration options

There are no options to configure after setup; the account is the only setting.

| Situation | What to do |
| --- | --- |
| The password changed | Home Assistant asks for the new one through a re-authentication prompt. |
| The username was wrong, or the account's email changed | Settings > Devices & services > SleepIQ (with massage) > three dots > Reconfigure. Leave the password blank to keep the stored one. |
| You want a second SleepIQ account | Add integration. Reconfigure refuses to point an entry at a different account, which would be a second entry with its own beds and history. |

## Examples

Start a 20 minute low foot massage on one side at 22:00. The timer is set first and the motor started straight after, because the bed drops an idle timer (see the known limitations).

```yaml
automation:
  - alias: Bedtime foot massage
    triggers:
      - trigger: time
        at: "22:00:00"
    actions:
      - action: number.set_value
        target:
          entity_id: number.bedroom_alex_massage_timer
        data:
          value: 20
      - action: select.select_option
        target:
          entity_id: select.bedroom_alex_foot_massage_speed
        data:
          option: low
```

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

## Why core does not have it

The gap is not in Home Assistant, and it is not that beds lack the hardware.

`asyncsleepiq`, the library core depends on, can write massage but never reads it. `SleepIQFoundation.set_foundation_massage()` ships and works, but the library has no massage object, nothing calls `GET bed/{id}/foundation/massage`, and the response fields (`footMassageMotorSpeed`, `headMassageMotorSpeed`, `waveMode`, `massageTimer`) appear nowhere in it.

Without readback there is no state for an entity to display, so core exposes none. This repo fills in the read half and reuses the library's existing write half: no library fork, no patched dependency.

## Relationship to core's SleepIQ

There is no migration from core. Both integrations sign in to the same account and create their own devices and entities.

| Situation | What happens |
| --- | --- |
| Core `sleepiq` is already set up | Nothing. Its config entry, entities and history stay under domain `sleepiq`. |
| Both are set up | Two sets of entities for the same bed. The second set's entity ids get a `_2` suffix, because the names collide. |
| You want one set | Delete core's config entry: Settings > Devices & services > SleepIQ > three dots > Delete. Its entities and their history go with it. |
| You add this one while core is signed in to the same account | After sign-in the setup says so and names where to delete core's entry. Submit adds this one. |
| A bed is discovered by DHCP | One card if core `sleepiq` is set up, because core's card only appears while core has no entry. Two otherwise, one per integration: take SleepIQ (with massage). Core's matcher is in Home Assistant itself; dropping this repo's matcher would leave core's card alone. |

Unique ids are registered against this integration's own platform, so they never collide with core's even where the id string is the same.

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

## Use cases

- Start a foot massage at bedtime and let the timer stop it, without reaching for the remote.
- Stop a massage automatically when its sleeper gets out of bed.
- Show the remaining massage time on a bedside dashboard next to the firmness and position controls.
- Put the whole bed to bed: flat preset, lights off, massage off, in one script.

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

Measurements taken on hardware, the timer behaviour and the details of the full-body patterns are in [docs/massage-behavior.md](docs/massage-behavior.md).

## Troubleshooting

| Symptom | Cause | What to do |
| --- | --- | --- |
| Log at startup: a custom integration `sleepiq_massage` has not been tested by Home Assistant | Every custom integration logs this | Nothing |
| Labels show as raw keys, such as `component.sleepiq_massage.entity.select.massage_mode.state.soothe` | The `translations/` folder is not in `custom_components/sleepiq_massage/` | Copy the whole folder from this repository and restart |
| Home Assistant asks you to re-authenticate | The SleepNumber cloud rejected the stored password | Enter the current one. If it keeps coming back, sign in to the SleepIQ app to check the account is not locked |
| Everything is unavailable | The cloud is unreachable or returning errors. The log carries one line when the poll first fails and one when it recovers, nothing in between | Check the SleepIQ app. If it works, download the diagnostics and open an issue |
| No massage entities for the bed | The foundation did not report the massage board | Download the diagnostics and read `foundation.features.hasMassageAndLight`. If it is `false` and the bed has massage, open an issue with the diagnostics attached; the gating flag would need widening |
| The massage stops after a few seconds | A Full Body pattern was selected | Use the head and foot speeds instead. See [Massage behavior](docs/massage-behavior.md#known-limitations) |
| The timer reads 0 shortly after it was set | No massage was started inside the bed's arming window | Set the timer, then start a speed straight after, as in the examples |
| "The bed did not accept the change" or "The bed did not accept the massage change" | The cloud refused the write; the entity keeps its last known state | Try again. If it persists, the error text carries the API's response code |
| "The bed cannot be set to that" | The value was outside what the bed accepts, such as a firmness outside 5-100 or a foot warming time outside 30-360 | Use a value in range. The message carries the library's own explanation |
| A repair notice about the SleepIQ YAML configuration | The `sleepiq_massage:` block in `configuration.yaml` was imported into a config entry and now does nothing | Delete the block and restart. The notice clears with it and the account keeps working from the config entry |
| Two of every entity, or entity ids ending in `_2` | Core's `sleepiq` is set up on the same account | Delete one of the two config entries. See Relationship to core's SleepIQ |

Diagnostics: Settings > Devices & services > SleepIQ (with massage) > three dots > Download diagnostics. The file lists the beds, sleepers, foundation features and the raw massage block, with the account, the bed's name, its MAC address and the sleepers' first names redacted. The mode select also keeps the raw massage block as attributes, so it can be watched live while the vendor app drives the bed.

## Removal

1. Settings > Devices & services > SleepIQ (with massage) > three dots > Delete removes the config entry, its devices and entities.
2. Remove the component: in HACS, open SleepIQ (with massage) and choose Remove; for a manual install delete `custom_components/sleepiq_massage/`.
3. Restart Home Assistant.

Nothing is stored outside the config entry. Core's `sleepiq`, if it is set up, is untouched: it has its own config entry, its own entities and its own history.

## Development

| | |
|---|---|
| Offline checks | `python tools/validate_local.py` |
| Tests | `python -m pytest tests -q` runs the massage model suite and the Home Assistant layer suite |
| Brand images | `python tools/make_brand.py` regenerates `custom_components/sleepiq_massage/brand/` and measures what it wrote |
| CI | the GitHub Tests workflow runs ruff, both suites over one coverage total gated at 95%, mypy in strict mode and the validator on every push |

The validator, the scans it runs, the test environment and the steps to resync with core are in [docs/development.md](docs/development.md).

## Licence

The project is MIT, in `LICENSE`. Most of `custom_components/sleepiq_massage/` is derived from Home Assistant core's `sleepiq` at tag 2026.8.2 and stays under Apache-2.0, whose text is in `docs/licenses/Apache-2.0.txt`. `massage.py`, `diagnostics.py` and `quality_scale.yaml` have no upstream counterpart and are MIT like the rest of the project. `translations/en.json` is core's `strings.json` moved to the path a custom integration ships, and stays Apache-2.0. `NOTICE` carries the file-by-file split.

## Upstreaming

The proper fix is upstream: add a massage object to `asyncsleepiq` (read and write, wired into `init_features()` / `update()`), then add the entities to `home-assistant/core`. The derived files are already Apache-2.0, which is core's own licence, so they move upstream unchanged.

## Credits

`custom_components/sleepiq_massage/` is derived from the Home Assistant `sleepiq` integration by @mfugate1 and @kbickar. See `NOTICE`.

The underlying API behaviour was confirmed by capturing the SleepIQ Android app's own traffic.
