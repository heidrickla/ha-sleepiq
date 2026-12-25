"""Setup, its failures, polling, the account's beds, and the id migration.

Vendored from core's tests/components/sleepiq/test_init.py at tag 2026.8.2
where it applies, plus what this repository adds on top: a login failure
during a poll starts reauth instead of logging a traceback every minute, the
account's bed list is followed as beds are added and removed, the YAML block
raises a repair issue, and entities that exist once per side but were created
under a sleeper-keyed unique id - this project's first massage release, and
core's own foot warmer and core climate selects - are migrated to side-keyed
ones.
"""

import logging
from unittest.mock import MagicMock, patch

from asyncsleepiq.exceptions import (
    SleepIQAPIException,
    SleepIQLoginException,
    SleepIQTimeoutException,
)
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_USERNAME, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.setup import async_setup_component
from homeassistant.util.dt import utcnow
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.sleepiq_massage.const import (
    CORE_CLIMATE,
    DOMAIN,
    FOOT_WARMER,
    FOOT_WARMING_TIMER,
    IS_IN_BED,
    ISSUE_DEPRECATED_YAML,
    MASSAGE_MODE,
    MASSAGE_TIMER,
    PRESSURE,
    SLEEP_NUMBER,
)
from custom_components.sleepiq_massage.coordinator import UPDATE_INTERVAL

from .conftest import (
    BED_2_ID,
    BED_2_NAME_LOWER,
    BED_ID,
    BED_NAME_LOWER,
    SLEEPER_L_ID,
    SLEEPER_L_NAME,
    SLEEPER_L_NAME_LOWER,
    SLEEPER_R_ID,
    COOKIE,
    SESSION_KEY,
    SLEEPIQ_CONFIG,
    make_bed,
    response_shaped_text,
    massage_reads,
    setup_platform,
)

MODE_L = f"select.{BED_NAME_LOWER}_{SLEEPER_L_NAME_LOWER}_massage_mode"
IN_BED_L = f"binary_sensor.{BED_NAME_LOWER}_{SLEEPER_L_NAME_LOWER}_is_in_bed"
IN_BED_L_2 = f"binary_sensor.{BED_2_NAME_LOWER}_{SLEEPER_L_NAME_LOWER}_is_in_bed"


async def test_unload_entry(hass: HomeAssistant, mock_asyncsleepiq) -> None:
    """Test unloading the SleepIQ entry."""
    entry = await setup_platform(hass, ["select"])
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get(MODE_L).state == STATE_UNAVAILABLE


async def test_entry_setup_login_error(hass: HomeAssistant, mock_asyncsleepiq) -> None:
    """A rejected login is an auth failure, which starts reauth, not a retry."""
    mock_asyncsleepiq.login.side_effect = SleepIQLoginException
    entry = await setup_platform(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_entry_setup_timeout_error(
    hass: HomeAssistant, mock_asyncsleepiq
) -> None:
    """A timeout at login is retried."""
    mock_asyncsleepiq.login.side_effect = SleepIQTimeoutException
    entry = await setup_platform(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_api_error(hass: HomeAssistant, mock_asyncsleepiq) -> None:
    """An API error while reading the beds is retried."""
    mock_asyncsleepiq.init_beds.side_effect = SleepIQAPIException(500, "boom")
    entry = await setup_platform(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_api_timeout(hass: HomeAssistant, mock_asyncsleepiq) -> None:
    """A timeout while reading the beds is retried."""
    mock_asyncsleepiq.init_beds.side_effect = SleepIQTimeoutException
    entry = await setup_platform(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_update_interval(hass: HomeAssistant, mock_asyncsleepiq) -> None:
    """Bed status and the massage block are both read on every poll."""
    await setup_platform(hass, ["select"])
    assert mock_asyncsleepiq.fetch_bed_statuses.call_count == 1
    assert massage_reads(mock_asyncsleepiq) == [f"bed/{BED_ID}/foundation/massage"]

    async_fire_time_changed(hass, utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert mock_asyncsleepiq.fetch_bed_statuses.call_count == 2
    assert massage_reads(mock_asyncsleepiq) == [f"bed/{BED_ID}/foundation/massage"] * 2
    # The account's bed list is re-read on every poll, but only re-enumerated
    # when it changes.
    assert mock_asyncsleepiq.init_beds.call_count == 1


async def test_a_login_failure_while_polling_starts_reauth(
    hass: HomeAssistant, mock_asyncsleepiq
) -> None:
    """The library re-logs in on a 401; if that fails, the user is asked, once."""
    await setup_platform(hass, ["select"])
    assert hass.states.get(MODE_L).state == "off"

    mock_asyncsleepiq.fetch_bed_statuses.side_effect = SleepIQLoginException(
        "Incorrect username or password"
    )
    # The scheduled refresh runs as a background task; wait for it.
    async_fire_time_changed(hass, utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert hass.states.get(MODE_L).state == STATE_UNAVAILABLE
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_an_api_error_while_polling_marks_entities_unavailable_then_recovers(
    hass: HomeAssistant, mock_asyncsleepiq
) -> None:
    """A failed massage read takes the coordinator down until the next good poll."""
    await setup_platform(hass, ["select"])

    answer_normally = mock_asyncsleepiq.get.side_effect
    mock_asyncsleepiq.get.side_effect = SleepIQAPIException(500, "boom")
    async_fire_time_changed(hass, utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(MODE_L).state == STATE_UNAVAILABLE
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)

    mock_asyncsleepiq.get.side_effect = answer_normally
    async_fire_time_changed(hass, utcnow() + 2 * UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(MODE_L).state == "off"


async def poll(hass: HomeAssistant, number: int) -> None:
    """Run the scheduled poll that comes that many intervals after setup."""
    async_fire_time_changed(hass, utcnow() + number * UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_one_timed_out_poll_keeps_the_last_data(
    hass: HomeAssistant,
    mock_asyncsleepiq,
    mock_bed: MagicMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A slow cloud is not an outage: the entities ride out a missed poll."""
    await setup_platform(hass, ["select", "binary_sensor"])
    answer_normally = mock_asyncsleepiq.get.side_effect

    mock_asyncsleepiq.get.side_effect = SleepIQTimeoutException("slow")
    await poll(hass, 1)
    assert hass.states.get(MODE_L).state == STATE_OFF
    assert hass.states.get(IN_BED_L).state == STATE_ON

    mock_asyncsleepiq.get.side_effect = answer_normally
    mock_bed.sleepers[0].in_bed = False
    await poll(hass, 2)
    assert hass.states.get(IN_BED_L).state == STATE_OFF
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)


async def test_an_outage_marks_entities_unavailable_and_is_logged_once(
    hass: HomeAssistant, mock_asyncsleepiq, caplog: pytest.LogCaptureFixture
) -> None:
    """The third timeout in a row is an outage: one line then, one on recovery."""
    caplog.set_level(logging.INFO)
    await setup_platform(hass, ["select"])
    answer_normally = mock_asyncsleepiq.get.side_effect

    mock_asyncsleepiq.get.side_effect = SleepIQTimeoutException("slow")
    seen = []
    for number in range(1, 5):
        await poll(hass, number)
        seen.append(hass.states.get(MODE_L).state)
    assert seen == [STATE_OFF, STATE_OFF, STATE_UNAVAILABLE, STATE_UNAVAILABLE]
    assert caplog.text.count("Timed out fetching bed data from SleepIQ") == 1
    assert "data recovered" not in caplog.text
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)

    mock_asyncsleepiq.get.side_effect = answer_normally
    await poll(hass, 5)
    assert hass.states.get(MODE_L).state == STATE_OFF
    assert caplog.text.count("data recovered") == 1

    # The good poll grants the tolerance again.
    mock_asyncsleepiq.get.side_effect = SleepIQTimeoutException("slow")
    await poll(hass, 6)
    assert hass.states.get(MODE_L).state == STATE_OFF


async def test_a_timeout_does_not_end_an_outage(
    hass: HomeAssistant, mock_asyncsleepiq, caplog: pytest.LogCaptureFixture
) -> None:
    """After a refused poll, a timeout is more of the same, not a recovery."""
    caplog.set_level(logging.INFO)
    await setup_platform(hass, ["select"])

    mock_asyncsleepiq.get.side_effect = SleepIQAPIException(503, "boom")
    await poll(hass, 1)
    mock_asyncsleepiq.get.side_effect = SleepIQTimeoutException("slow")
    await poll(hass, 2)

    assert hass.states.get(MODE_L).state == STATE_UNAVAILABLE
    assert "data recovered" not in caplog.text


async def test_a_timeout_does_not_hide_a_login_failure(
    hass: HomeAssistant, mock_asyncsleepiq, mock_bed: MagicMock
) -> None:
    """A rejected password starts reauth even when a read beside it timed out."""
    await setup_platform(hass, ["select"])

    mock_asyncsleepiq.fetch_bed_statuses.side_effect = SleepIQTimeoutException("slow")
    await poll(hass, 1)
    assert hass.states.get(MODE_L).state == STATE_OFF

    mock_bed.foundation.update_foundation_status.side_effect = SleepIQLoginException(
        "Incorrect username or password"
    )
    await poll(hass, 2)
    assert hass.states.get(MODE_L).state == STATE_UNAVAILABLE
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_a_timeout_on_the_first_poll_retries_the_setup(
    hass: HomeAssistant, mock_asyncsleepiq
) -> None:
    """With no good data yet there is nothing to keep."""
    mock_asyncsleepiq.fetch_bed_statuses.side_effect = SleepIQTimeoutException("slow")
    entry = await setup_platform(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_the_slower_coordinators_ride_out_timeouts_too(
    hass: HomeAssistant, mock_asyncsleepiq, mock_bed: MagicMock
) -> None:
    """The pause mode and the sleep data follow the same rule."""
    entry = await setup_platform(hass, ["switch", "sensor"])
    data = entry.runtime_data
    mock_bed.fetch_pause_mode.side_effect = SleepIQTimeoutException("slow")
    mock_bed.sleepers[0].fetch_sleep_data.side_effect = SleepIQTimeoutException("slow")

    for coordinator in (data.pause_coordinator, data.sleep_data_coordinator):
        seen = []
        for _ in range(3):
            await coordinator.async_refresh()
            seen.append(coordinator.last_update_success)
        assert seen == [True, True, False]


async def test_a_bed_without_the_massage_board_gets_no_massage_entities(
    hass: HomeAssistant, mock_asyncsleepiq, mock_bed: MagicMock
) -> None:
    """No board, no controls, and no request for a block the bed does not have."""
    mock_bed.foundation.features["hasMassageAndLight"] = False
    await setup_platform(hass, ["select", "number"])

    assert not [s for s in hass.states.async_all() if "massage" in s.entity_id]
    assert massage_reads(mock_asyncsleepiq) == []


async def test_a_bed_added_to_the_account_appears_on_the_next_poll(
    hass: HomeAssistant,
    account: dict[str, MagicMock],
    second_bed: MagicMock,
    mock_asyncsleepiq,
) -> None:
    """A bed bought later needs no reload: the poll reads the account."""
    await setup_platform(hass, ["binary_sensor"])
    assert hass.states.get(IN_BED_L) is not None
    assert hass.states.get(IN_BED_L_2) is None

    account[BED_2_ID] = second_bed
    async_fire_time_changed(hass, utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)

    # The list changed, so the account was enumerated again.
    assert mock_asyncsleepiq.init_beds.call_count == 2
    assert hass.states.get(IN_BED_L_2) is not None
    assert hass.states.get(IN_BED_L) is not None
    assert massage_reads(mock_asyncsleepiq)[-1] == f"bed/{BED_2_ID}/foundation/massage"


async def test_the_beds_already_set_up_keep_the_objects_their_entities_read(
    hass: HomeAssistant,
    account: dict[str, MagicMock],
    second_bed: MagicMock,
    mock_bed: MagicMock,
    mock_asyncsleepiq,
) -> None:
    """Re-reading the account must not orphan the entities already created.

    init_beds() builds a new object for every bed. An entity holds the object
    it was created with, so taking the new one for a bed that was already set
    up would leave every entity of that bed reading a copy nothing updates.
    """
    await setup_platform(hass, ["binary_sensor"])

    def _rebuild_every_bed() -> None:
        mock_asyncsleepiq.beds.clear()
        mock_asyncsleepiq.beds.update(
            {
                bed_id: make_bed(
                    bed_id,
                    bed.name,
                    bed.mac_addr,
                    sleeper_ids=(
                        bed.sleepers[0].sleeper_id,
                        bed.sleepers[1].sleeper_id,
                    ),
                )
                for bed_id, bed in account.items()
            }
        )

    mock_asyncsleepiq.init_beds.side_effect = _rebuild_every_bed
    account[BED_2_ID] = second_bed
    async_fire_time_changed(hass, utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert mock_asyncsleepiq.beds[BED_ID] is mock_bed
    assert hass.states.get(IN_BED_L_2) is not None

    # The kept object is still the one the entity reads.
    mock_bed.sleepers[0].in_bed = False
    async_fire_time_changed(hass, utcnow() + 2 * UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(IN_BED_L).state == STATE_OFF


async def test_a_timeout_while_the_account_is_re_read_keeps_the_beds(
    hass: HomeAssistant,
    account: dict[str, MagicMock],
    second_bed: MagicMock,
    mock_bed: MagicMock,
    mock_asyncsleepiq,
) -> None:
    """init_beds() empties the client's beds first; the old ones come back."""
    await setup_platform(hass, ["binary_sensor"])
    init_beds = mock_asyncsleepiq.init_beds.side_effect

    def _time_out_half_way() -> None:
        mock_asyncsleepiq.beds = {BED_ID: make_bed()}
        raise SleepIQTimeoutException("slow")

    mock_asyncsleepiq.init_beds.side_effect = _time_out_half_way
    account[BED_2_ID] = second_bed
    await poll(hass, 1)
    assert mock_asyncsleepiq.beds == {BED_ID: mock_bed}
    assert hass.states.get(IN_BED_L).state == STATE_ON

    mock_asyncsleepiq.init_beds.side_effect = init_beds
    await poll(hass, 2)
    assert mock_asyncsleepiq.beds == {BED_ID: mock_bed, BED_2_ID: second_bed}
    assert hass.states.get(IN_BED_L_2) is not None


async def test_a_bed_removed_from_the_account_loses_its_device(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    account: dict[str, MagicMock],
    second_bed: MagicMock,
    mock_asyncsleepiq,
) -> None:
    """A bed sold on stops being a device instead of going unavailable forever."""
    account[BED_2_ID] = second_bed
    await setup_platform(hass, ["binary_sensor"])
    assert device_registry.async_get_device(identifiers={(DOMAIN, BED_2_ID)})
    assert hass.states.get(IN_BED_L_2) is not None

    del account[BED_2_ID]
    async_fire_time_changed(hass, utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert device_registry.async_get_device(identifiers={(DOMAIN, BED_2_ID)}) is None
    assert hass.states.get(IN_BED_L_2) is None
    # The bed that is still there keeps its device and its entities.
    assert device_registry.async_get_device(identifiers={(DOMAIN, BED_ID)})
    assert hass.states.get(IN_BED_L) is not None


async def test_an_empty_bed_list_is_a_hiccup_not_a_removal(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    account: dict[str, MagicMock],
    mock_asyncsleepiq,
) -> None:
    """A cloud answering with no beds at all must not delete the household."""
    await setup_platform(hass, ["binary_sensor"])
    account.clear()

    async_fire_time_changed(hass, utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert mock_asyncsleepiq.init_beds.call_count == 1
    assert device_registry.async_get_device(identifiers={(DOMAIN, BED_ID)})
    assert hass.states.get(IN_BED_L) is not None


async def test_the_yaml_block_raises_a_repair_issue(
    hass: HomeAssistant, issue_registry: ir.IssueRegistry, mock_asyncsleepiq
) -> None:
    """The account is imported once; the YAML that is left over says so."""
    with (
        patch("asyncsleepiq.AsyncSleepIQ.login"),
        patch("custom_components.sleepiq_massage.PLATFORMS", []),
    ):
        assert await async_setup_component(hass, DOMAIN, {DOMAIN: SLEEPIQ_CONFIG})
        await hass.async_block_till_done()

    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    issue = issue_registry.async_get_issue(DOMAIN, ISSUE_DEPRECATED_YAML)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.translation_key == ISSUE_DEPRECATED_YAML


async def test_no_yaml_no_repair_issue(
    hass: HomeAssistant, issue_registry: ir.IssueRegistry, mock_asyncsleepiq
) -> None:
    """An account set up from the UI has nothing to clean up."""
    await setup_platform(hass, [])
    assert issue_registry.async_get_issue(DOMAIN, ISSUE_DEPRECATED_YAML) is None


async def test_unique_id_migration(
    hass: HomeAssistant, entity_registry: er.EntityRegistry, mock_asyncsleepiq
) -> None:
    """Core's sensor unique-id migrator still runs (core's own test).

    The old ids are seeded on this integration's own entry.
    er.async_migrate_entries visits only that entry's entities, so this drives
    the migrator; it is not an upgrade from core's sleepiq.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=SLEEPIQ_CONFIG,
        unique_id=SLEEPIQ_CONFIG[CONF_USERNAME].lower(),
    )
    entry.add_to_hass(hass)
    old_ids = {
        sensor_type: f"{BED_ID}_{SLEEPER_L_NAME}_{sensor_type}"
        for sensor_type in (IS_IN_BED, PRESSURE, SLEEP_NUMBER)
    }
    for sensor_type, old_id in old_ids.items():
        entity_registry.async_get_or_create(
            "sensor",
            DOMAIN,
            old_id,
            suggested_object_id=f"old_{sensor_type}",
            config_entry=entry,
        )
    # A sleeper who has since left the account keeps the id it was given.
    entity_registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{BED_ID}_Departed_{IS_IN_BED}",
        suggested_object_id="departed",
        config_entry=entry,
    )

    with patch("custom_components.sleepiq_massage.PLATFORMS", []):
        assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    for sensor_type in old_ids:
        assert entity_registry.async_get(f"sensor.old_{sensor_type}").unique_id == (
            f"{SLEEPER_L_ID}_{sensor_type}"
        )
    assert entity_registry.async_get("sensor.departed").unique_id == (
        f"{BED_ID}_Departed_{IS_IN_BED}"
    )


async def test_the_side_keyed_migrator_rewrites_a_sleeper_keyed_id(
    hass: HomeAssistant, entity_registry: er.EntityRegistry, mock_asyncsleepiq
) -> None:
    """A sleeper-keyed id on this integration's own entry moves to the side.

    The ids are seeded here. er.async_migrate_entries visits only the entities
    of the entry it is given, and no released version of sleepiq_massage wrote
    sleeper-keyed ids, so this drives the migrator rather than an upgrade.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=SLEEPIQ_CONFIG,
        unique_id=SLEEPIQ_CONFIG[CONF_USERNAME].lower(),
    )
    entry.add_to_hass(hass)
    entity_registry.async_get_or_create(
        "select",
        DOMAIN,
        f"{SLEEPER_L_ID}_{MASSAGE_MODE}",
        suggested_object_id="old_mode",
        config_entry=entry,
    )
    entity_registry.async_get_or_create(
        "number",
        DOMAIN,
        f"{SLEEPER_L_ID}_{MASSAGE_TIMER}",
        suggested_object_id="old_timer",
        config_entry=entry,
    )
    # Something that is not a massage id and must be left alone.
    entity_registry.async_get_or_create(
        "light", DOMAIN, f"{BED_ID}-light-1", config_entry=entry
    )
    # A massage entity of a sleeper who has left the account keeps its id.
    entity_registry.async_get_or_create(
        "select",
        DOMAIN,
        f"00000_{MASSAGE_MODE}",
        suggested_object_id="departed_mode",
        config_entry=entry,
    )

    with patch("custom_components.sleepiq_massage.PLATFORMS", ["select", "number"]):
        assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    assert entity_registry.async_get("select.old_mode").unique_id == (
        f"{BED_ID}_L_{MASSAGE_MODE}"
    )
    assert entity_registry.async_get("number.old_timer").unique_id == (
        f"{BED_ID}_L_{MASSAGE_TIMER}"
    )
    assert entity_registry.async_get_entity_id("light", DOMAIN, f"{BED_ID}-light-1")
    assert entity_registry.async_get("select.departed_mode").unique_id == (
        f"00000_{MASSAGE_MODE}"
    )
    # The migrated entities are the live ones, not orphans beside new copies.
    assert hass.states.get("select.old_mode").state == "off"
    assert hass.states.get("number.old_timer").state == "12.0"
    assert hass.states.get(MODE_L) is None


async def test_comfort_select_unique_ids_move_from_the_sleeper_to_the_side(
    hass: HomeAssistant, entity_registry: er.EntityRegistry, mock_asyncsleepiq
) -> None:
    """The foot warmer and core climate selects are keyed on the side now.

    Core keys them on the sleeper, which collides on a bed where only one side
    has a sleeper registered. An entity installed under core's id keeps its
    entity id and its history.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=SLEEPIQ_CONFIG,
        unique_id=SLEEPIQ_CONFIG[CONF_USERNAME].lower(),
    )
    entry.add_to_hass(hass)
    entity_registry.async_get_or_create(
        "select",
        DOMAIN,
        f"{SLEEPER_L_ID}_{FOOT_WARMER}",
        suggested_object_id="old_warmer",
        config_entry=entry,
    )
    entity_registry.async_get_or_create(
        "select",
        DOMAIN,
        f"{SLEEPER_R_ID}_{CORE_CLIMATE}",
        suggested_object_id="old_climate",
        config_entry=entry,
    )
    # The timer numbers were keyed on the side already and must not move.
    entity_registry.async_get_or_create(
        "number",
        DOMAIN,
        f"{BED_ID}_L_{FOOT_WARMING_TIMER}",
        suggested_object_id="warmer_timer",
        config_entry=entry,
    )

    with patch("custom_components.sleepiq_massage.PLATFORMS", ["select", "number"]):
        assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    assert entity_registry.async_get("select.old_warmer").unique_id == (
        f"{BED_ID}_L_{FOOT_WARMER}"
    )
    assert entity_registry.async_get("select.old_climate").unique_id == (
        f"{BED_ID}_R_{CORE_CLIMATE}"
    )
    assert entity_registry.async_get("number.warmer_timer").unique_id == (
        f"{BED_ID}_L_{FOOT_WARMING_TIMER}"
    )
    # The migrated entities are the live ones, not orphans beside new copies.
    assert hass.states.get("select.old_warmer").state == "off"
    assert hass.states.get("select.old_climate").state == "off"


async def test_a_setup_error_never_carries_the_response_text(
    hass: HomeAssistant, mock_asyncsleepiq, caplog: pytest.LogCaptureFixture
) -> None:
    """The retry reason names the status code, not the session key."""
    mock_asyncsleepiq.init_beds.side_effect = SleepIQAPIException(
        503, response_shaped_text(503)
    )
    entry = await setup_platform(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "HTTP 503" in caplog.text
    for secret in (SESSION_KEY, COOKIE):
        assert secret not in caplog.text
        assert secret not in str(entry.reason)


async def test_a_polling_error_never_carries_the_response_text(
    hass: HomeAssistant, mock_asyncsleepiq, caplog: pytest.LogCaptureFixture
) -> None:
    """A failed poll is logged and shown by its status code only."""
    entry = await setup_platform(hass, ["select"])

    mock_asyncsleepiq.get.side_effect = SleepIQAPIException(
        503, response_shaped_text(503)
    )
    async_fire_time_changed(hass, utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert hass.states.get(MODE_L).state == STATE_UNAVAILABLE
    failure = entry.runtime_data.data_coordinator.last_exception
    assert failure is not None
    assert failure.translation_placeholders == {"error": "HTTP 503"}
    for secret in (SESSION_KEY, COOKIE):
        assert secret not in caplog.text
        assert secret not in str(failure)
