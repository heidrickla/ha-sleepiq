# SleepIQ (with massage)

Connect a Sleep Number bed to Home Assistant and control each side's massage pattern, head and foot motor speeds, and timer alongside the bed's firmness, positions, presets and sleep data.

![The SleepIQ device page showing an example bed’s firmness, massage, warming and position controls](docs/images/device.png)

The example bed uses test data.

## Install

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=heidrickla&repository=ha-sleepiq&category=integration)

1. Add the custom repository through the button, download SleepIQ (with massage) in HACS and restart Home Assistant.
2. Open the setup flow and sign in with the email address and password you use in the SleepIQ app. One entry adds every bed on the account.

[![Open your Home Assistant instance and start setting up SleepIQ (with massage).](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=sleepiq_massage)

You can also copy `custom_components/sleepiq_massage/` into your Home Assistant configuration's `custom_components/` folder and restart. Then go to Settings → Devices & services → Add integration → SleepIQ (with massage).

If Home Assistant discovers the bed, choose SleepIQ (with massage). A built-in SleepIQ entry for the same account creates a separate set of devices and entities. The setup flow calls this out before you add the second set.

## Requirements

Home Assistant 2026.8.0 or newer, a SleepIQ account with a registered bed, and access to the Sleep Number cloud. Massage controls appear for a FlexFit foundation that reports the massage board. Other controls depend on the features the bed reports. The [feature reference](docs/reference.md#supported-devices) describes the supported foundations.

## What you get

- Per-side massage on compatible foundations, including full-body patterns, independent head and foot speeds, and a timer up to 60 minutes. The integration refreshes the controls from the bed's reported state after a change.
- Firmness, head and foot positions, foundation presets, under-bed lights, pause mode, pressure sensor calibration and a stop-pump button.
- Per-sleeper occupancy, pressure, firmness, sleep score, duration, heart rate, breathing rate and heart rate variability. Beds with the relevant hardware also expose foot warming or climate settings and timers for each side.
- Bed discovery through Home Assistant and automatic updates to the device list when the account's beds change.

After setup, select a bed under Settings → Devices & services → SleepIQ (with massage) to find its controls and sensors. A compatible foundation shows massage controls for each side. The device page lists the entity IDs you can use in automations.

## Example

Start a 20-minute low foot massage at 22:00. Set the timer first, then start the motor. Replace the two example entity IDs with the IDs for your bed and sleeper.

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

The bed uses separate full-body patterns and head or foot speeds. The [massage behavior guide](docs/massage-behavior.md) explains the timer and how switching controls affects the current settings.

## Documentation

- [Setup, discovery, account changes and troubleshooting](docs/configuration.md)
- [Supported beds, entities and more examples](docs/reference.md)
- [Massage behavior](docs/massage-behavior.md)
- [Development and tests](docs/development.md)
- [Changelog](CHANGELOG.md)
- [MIT license](LICENSE) and [upstream notices](NOTICE). Files derived from Home Assistant are covered by [Apache 2.0](docs/licenses/Apache-2.0.txt).
