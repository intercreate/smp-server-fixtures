"""The MCUboot mode an app was built for, and what its serial-recovery fixture preloads."""

from collections.abc import Callable
from typing import Final, Literal, NamedTuple, assert_never, get_args

type McubootMode = Literal[
    "single_app",
    "swap_using_offset",
    "swap_using_move",
    "swap_without_scratch",
    "swap_scratch",
    "overwrite_only",
    "ram_load",
    "ram_load_with_revert",
    "direct_xip",
    "direct_xip_with_revert",
    "firmware_updater",
    "single_app_ram_load",
]

MCUBOOT_MODES: Final[tuple[McubootMode, ...]] = get_args(McubootMode.__value__)
# slot0 mock_flash physical SRAM address for the mps2/an385 serial_recovery map:
# FlashSim @ 0x20040000 + slot0 flash offset 0x10000.
SLOT0_MOCK_FLASH_ADDR: Final = "0x20050000"
# slot0 of the mps2/an385 XIP map, where the image executes: flash_sim0's SSRAM1
# mirror @ 0x00500000 + slot0 flash offset 0x10000.
XIP_SLOT0_ADDR: Final = "0x00510000"


class Preload(NamedTuple):
    """Which signed app QEMU's loader drops into slot0, and where."""

    confirmed: bool
    addr: str


def mcuboot_mode(is_set: Callable[[str], bool]) -> McubootMode | None:
    """The mode among the app's ``CONFIG_MCUBOOT_BOOTLOADER_MODE_*`` choice.

    >>> mcuboot_mode({"CONFIG_MCUBOOT_BOOTLOADER_MODE_RAM_LOAD_WITH_REVERT"}.__contains__)
    'ram_load_with_revert'
    >>> mcuboot_mode({"CONFIG_MCUBOOT_BOOTLOADER_MODE_HAS_NO_DOWNGRADE"}.__contains__) is None
    True
    """
    return next(
        (
            mode
            for mode in MCUBOOT_MODES
            if is_set(f"CONFIG_MCUBOOT_BOOTLOADER_MODE_{mode.upper()}")
        ),
        None,
    )


def slot0_preload(mode: McubootMode | None) -> Preload | None:
    """What a serial-recovery fixture built for ``mode`` boots from, if anything.

    The revert modes boot only a marked image, so they preload the padded,
    confirmed one. Swap preloads nothing: QEMU's loader re-copies its payload on
    every reset, which would undo a swap, so the client installs the app through
    recovery.

    >>> slot0_preload("ram_load")
    Preload(confirmed=False, addr='0x20050000')
    >>> slot0_preload("ram_load_with_revert")
    Preload(confirmed=True, addr='0x20050000')
    >>> slot0_preload("direct_xip_with_revert")
    Preload(confirmed=True, addr='0x00510000')
    >>> slot0_preload("swap_using_offset") is None
    True
    """
    match mode:
        case "ram_load":
            return Preload(confirmed=False, addr=SLOT0_MOCK_FLASH_ADDR)
        case "ram_load_with_revert":
            return Preload(confirmed=True, addr=SLOT0_MOCK_FLASH_ADDR)
        case "direct_xip_with_revert":
            return Preload(confirmed=True, addr=XIP_SLOT0_ADDR)
        case (
            "single_app"
            | "swap_using_offset"
            | "swap_using_move"
            | "swap_without_scratch"
            | "swap_scratch"
            | "overwrite_only"
            | "direct_xip"
            | "firmware_updater"
            | "single_app_ram_load"
            | None
        ):
            return None
        case _:
            assert_never(mode)
