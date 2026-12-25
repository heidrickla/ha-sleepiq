# SleepIQ configuration

See the [quickstart](../README.md) to install and sign in.

## Sign-in fields

![The SleepIQ account sign-in form in Home Assistant](images/setup.png)

| Field | Required | What to enter |
| --- | --- | --- |
| Username | yes | The email address you sign in to the SleepIQ app with. One entry covers every bed on the account. |
| Password | yes | The password for that account. It is stored in the config entry and never shown again. |

## Discovery

A SleepNumber bed on the same network is picked up by Home Assistant's DHCP watcher. Core's `sleepiq` claims the same MAC prefix `64DBA0*` and Home Assistant appends a custom integration's matchers to core's list instead of replacing them, so one bed raises two cards: SleepIQ and SleepIQ (with massage). Take the second. Core's card stays in the discovered list until it is set up or ignored, and setting it up gives a second set of entities for the same bed. Core raises its card only while core has no config entry of its own, so a user who already runs core's `sleepiq` sees one card, this one.

The bed announces nothing about which SleepIQ account owns it, and this integration talks to the cloud rather than to the bed, so the card opens the same sign-in screen, followed by the same note when core is already signed in to the account. When this integration already has an entry its card is not raised again: one entry covers every bed on the account. A second bed, or the same bed on a new DHCP lease, does not raise a second card either. An entry of core's does not suppress this card, and this one does not suppress core's.

## Account changes

There are no options to configure after setup; the account is the only setting.

| Situation | What to do |
| --- | --- |
| The password changed | Home Assistant asks for the new one through a re-authentication prompt. |
| The username was wrong, or the account's email changed | Settings > Devices & services > SleepIQ (with massage) > three dots > Reconfigure. Leave the password blank to keep the stored one. |
| You want a second SleepIQ account | Add integration. Reconfigure refuses to point an entry at a different account, which would be a second entry with its own beds and history. |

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

## Troubleshooting

| Symptom | Cause | What to do |
| --- | --- | --- |
| Log at startup: a custom integration `sleepiq_massage` has not been tested by Home Assistant | Every custom integration logs this | Nothing |
| Labels show as raw keys, such as `component.sleepiq_massage.entity.select.massage_mode.state.soothe` | The `translations/` folder is not in `custom_components/sleepiq_massage/` | Copy the whole folder from this repository and restart |
| Home Assistant asks you to re-authenticate | The SleepNumber cloud rejected the stored password | Enter the current one. If it keeps coming back, sign in to the SleepIQ app to check the account is not locked |
| Everything is unavailable | The cloud is returning errors, or three polls in a row timed out. The log carries one line when the entities go unavailable and one when they recover, nothing in between | Check the SleepIQ app. If it works, download the diagnostics and open an issue |
| No massage entities for the bed | The foundation did not report the massage board | Download the diagnostics and read `foundation.features.hasMassageAndLight`. If it is `false` and the bed has massage, open an issue with the diagnostics attached; the gating flag would need widening |
| The massage stops after a few seconds | A Full Body pattern was selected | Use the head and foot speeds instead. See [Massage behavior](massage-behavior.md#known-limitations) |
| The timer reads 0 shortly after it was set | No massage was started inside the bed's arming window | Set the timer, then start a speed straight after, as in the [README example](../README.md#example) |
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
