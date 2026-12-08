# SMP Server Fixtures

SMP (MCUmgr) **server** fixtures for testing SMP client transports —
[smpclient](https://github.com/intercreate/smpclient) and
[smpmgr](https://github.com/intercreate/smpmgr) — without physical hardware.

native_sim and QEMU fixtures run as ordinary processes, so a client test suite
can launch one as a subprocess and drive it with a real transport. Each release
ships a machine-readable [`manifest.json`](#manifest) describing every fixture.

## Fixtures

| Family | Targets | What it's for |
| --- | --- | --- |
| **Base** (`serial`, `serial_raw`, `udp`) | native_sim | Every command group the target can host; default buffers. |
| **Buffer-size matrix** (`serial_buf<N>`, `udp_buf<N>`) | native_sim, qemu | Sweep `buf_size` = 96, 128, 256, 400, 512, 1024, 2048 to validate fragmentation/reassembly and client buffer math (incl. a non-multiple of the line length and an edge below it). |
| **mps2 buffer matrix** (`serial_recovery_buf<N>`) | mps2 | The do-it-all recovery image (below) swept across `buf_size` = 400, 512, 1024, 2048. mps2's UART paces the link and its 4 MB SRAM clears the RAM ceiling, so it round-trips a real buffer-filling message — by echo, fs upload, or img (DFU) upload — at sizes where native_sim is bursty and qemu_cortex_m0 is too small. |
| **`serial_bigrx`** | native_sim | Default buffers but a large UART RX pool — receives full multi-fragment messages the small default pool would drop. |
| **`serial_line512`** | native_sim | Accepts long (512 B) serial frame lines, for non-default client line lengths. |
| **`serial_noparams`** | native_sim | MCUmgr params command disabled — exercises the client's fallback when `buf_size` can't be read. |
| **`shell`** | native_sim, mps2 | SMP over the Zephyr shell — SMP shares the UART with the shell prompt and logs. |
| **`udp6`** | native_sim | UDP over IPv6 (`[::1]:1337`). |
| **`serial_fs`, `udp_fs`** | native_sim | littlefs mounted at `/lfs1` for fs-group file upload/download. |
| **`serial`** (roomy) | mps2 | Cortex-M3, 4 MB SRAM via a flash overlay: one runnable image with **every** non-img group, fs file round-trips, and large buffers. |
| **`serial_recovery`** | mps2 | Do-it-all MCUboot RAM_LOAD image — boots **straight into the full app** (every group incl. img) serving SMP on uart0 and logging on uart1. `os reset boot_mode=1` re-enters MCUboot **serial recovery** on demand (the boot mode is retained across the soft reset; slot0 is not, see [the loader note](#qemus-loader-re-copies-a-preload-on-every-reset)). Recovery advertises the MCUmgr params command, so a client can negotiate buffers against the bootloader (see `recovery_buf_size`). Launched with two QEMU loaders: the MCUboot `.hex` plus the `.signed.bin` dropped into slot0. |
| **`serial_recovery_raw`** | mps2 | The `serial_recovery` image, but both MCUboot recovery and the app speak the **raw** (non-console) SMP serial encoding — no base64/CRC/console framing, packets framed by the SMP header length (`CONFIG_BOOT_SERIAL_RAW_PROTOCOL` + `CONFIG_UART_MCUMGR_RAW_PROTOCOL`). For testing a client's raw serial transport against a real recovery server. Same two-loader launch as `serial_recovery`. |
| **`serial_recovery_raw_cobs`** | mps2 | The `serial_recovery_raw` image, but MCUboot recovery wraps each raw SMP packet as `COBS(header ‖ payload ‖ CRC16) ‖ 0x00` (`CONFIG_BOOT_SERIAL_RAW_PROTOCOL_COBS`) — a self-synchronising, CRC-checked framing. Needs an out-of-tree MCUboot patch ([intercreate/mcuboot#5](https://github.com/intercreate/mcuboot/pull/5)) carried by [`patches.yml`](patches.yml); built by the isolated `patched` CI leg so every other fixture stays on upstream sources. The app stays plain raw. |
| **`serial_recovery_revert`** | mps2 | The do-it-all recovery image under MCUboot **RAM_LOAD_WITH_REVERT**: an upload that isn't marked is erased at the next reset ("Erasing faulty image"), and a test-marked one boots once and is reverted unless the app confirms it. Recovery adds `MCUBOOT_SERIAL_DIRECT_IMAGE_UPLOAD` (recovery `image` 2 = the secondary slot) and `BOOT_SERIAL_IMG_GRP_IMAGE_STATE` (image state read and write), so it can stage an A/B update like the app. Slot0 is preloaded with the padded, confirmed `.signed.confirmed.bin`. Needs [zephyrproject-rtos/zephyr#107960](https://github.com/zephyrproject-rtos/zephyr/pull/107960) (Zephyr v4.5.0+), without which `img_mgmt` reports slot 0 as active in this mode. |
| **`serial_recovery_revert_direct_upload`** | mps2 | `serial_recovery_revert` with `CONFIG_MCUMGR_GRP_IMG_DIRECT_UPLOAD`: the app's upload `image` field is a slot + 1 (1 = slot 0, 2 = slot 1, 0 = any unused, non-active slot). |
| **`serial_recovery_swap`** | mps2 | Execute-in-place MCUboot in its default **swap** mode (swap-using-offset), with the same recovery Kconfigs as `serial_recovery_revert`. Nothing is preloaded: the device starts in serial recovery, and the client installs `.signed.bin` with a recovery `image` 0 upload. From then on, uploads, swaps, reverts and confirms persist across resets. |
| **`serial_recovery_swap_2_images`** | mps2 | `serial_recovery_swap` with two updateable images: the app's upload `image` field is an image index, and image 1 swaps between slot2 and slot3. MCUboot boots only once both primaries hold an image, so the client installs `.signed.bin` as image 0 (recovery `image` 0) and as image 1 (recovery `image` 3). Zephyr's default policy denies confirming image 1 (`IMG_MGMT_ERR_IMAGE_CONFIRMATION_DENIED`), so a test-marked image 1 swaps in at one reset and back at the next. |
| **`serial_recovery_swap_no_image_state`** | mps2 | `serial_recovery_swap` without `BOOT_SERIAL_IMG_GRP_IMAGE_STATE`: recovery still uploads to the slot `image` names, but lists no image flags and answers a state write with `ENOTSUP`. |
| **`serial_recovery_direct_xip_revert`** | mps2 | Execute-in-place MCUboot in **DIRECT_XIP_WITH_REVERT**: it runs the highest-version marked image in place from either slot. An image is linked for one slot, so the release also ships `.slot1.signed.bin`, built for slot 1; the app's next upload goes to the slot it isn't running from. Slot0 is preloaded with `.signed.confirmed.bin`. |
| **`serial`** | qemu_cortex_m0 | Merged MCUboot + signed app — exercises the img (DFU) group under emulation. |
| **`serial`, `ble`, `serial_recovery`** | nrf52840dk | Build-only images for a hardware bench. |

The mps2 MCUboot app fixtures enable `os bootloader_info`, so a client can read
the MCUboot mode (`query=mode`) the app was built for. Zephyr has no mode value
for RAM_LOAD, so the RAM_LOAD fixtures answer `-1`.

### Zephyr versions

Every fixture is built at each Zephyr release in the `zephyr` list of the build
matrix ([`build.yaml`](.github/workflows/build.yaml)); [`west.yml`](west.yml)
pins the newest for local builds. The manifest's `zephyr_version` tells the
copies apart. A fixture that needs what an older release lacks is not built
there: the matrix excludes its `sample.yaml` tag for that release.

| Tag | Needs |
| --- | --- |
| `mcuboot_raw_recovery` | MCUboot's raw serial recovery (mcu-tools/mcuboot@0d77e195) |
| `img_ram_load_with_revert` | [zephyrproject-rtos/zephyr#107960](https://github.com/zephyrproject-rtos/zephyr/pull/107960) |
| `mcuboot_xip_partition_address` | MCUboot jumping to the slot partition's address (mcu-tools/mcuboot@4b000fa1), where the mps2 XIP layout maps the slots |
| `mcuboot_serial_wait_for_dfu` | MCUboot building `BOOT_SERIAL_WAIT_FOR_DFU` in a swap mode (mcu-tools/mcuboot@229068b6) |

Recovery advertises the MCUmgr params command only where MCUboot has it
([`sysbuild.cmake`](apps/smp-server/sysbuild.cmake)); elsewhere
`recovery_buf_size` is `null`. MCUboot v2.5.0 (Zephyr v4.5.0) changed what serial recovery
reports: no `active` flag, and a test mark on a primary slot is refused
(`EINVAL`).

The authoritative, per-release list (with each fixture's transport, buffers,
groups, and launch command) is the [manifest](#manifest). Fixtures are defined
in [`apps/smp-server/sample.yaml`](apps/smp-server/sample.yaml).

> The emulated `serial_recovery` / mps2 fixture is a single MCUboot RAM_LOAD
> image that boots **straight into the full app** (every group incl. img) and
> re-enters recovery on demand: `os reset boot_mode=1` (retained boot mode)
> drops back into MCUboot serial recovery. The image slots live in a non-erased
> RAM-backed flash simulator, so slot1 keeps what is written to it across resets.
> See [Use a fixture](#use-a-fixture) for the two-loader launch.

### QEMU's loader re-copies a preload on every reset

QEMU's `-device loader` registers a ROM blob, which QEMU writes again at every
system reset, including a guest-requested one. So whatever a client writes to a
preloaded slot is undone at the next reset. The fixtures that boot straight into
the app preload slot0: an upload to slot1 persists, but an upload to slot0 (such
as recovery's default `image` 0) is lost at the reset. The swap fixtures preload
nothing for this reason.

### Upgrade images for the revert fixtures

In the revert modes MCUboot boots the highest-version image, and slot0 wins a
tie. Every shipped image is version 0.0.0, so an upgrade has to be re-versioned
before upload. The images are hash-only (`SB_CONFIG_BOOT_SIGNATURE_TYPE_NONE`):
rewrite the version in the header and recompute the SHA256 TLV over the header
and body. For `serial_recovery_direct_xip_revert`, the image for slot1 is
`.slot1.signed.bin`.

## Get a fixture

Prebuilt fixtures are attached to GitHub releases as
`zephyr_<zephyr-version>_smp_server_<git-sha>_<target>_<config>.<ext>` with a
`SHA256SUMS` and a `manifest.json`. Extensions: `.exe` (native_sim), `.hex` (a
plain emulated image), `.merged.hex` (MCUboot + app), `.signed.bin` (the app
image to upload via the img group), `.signed.confirmed.bin` (the app padded to a
slot with a confirmed trailer, preloaded by the revert fixtures) and
`.slot1.signed.bin` (the app linked for slot1, for direct-XIP). Every build is kept as a permanent release
tagged by its commit SHA, and the newest is always marked as the repo's
[latest release](https://github.com/intercreate/smp-server-fixtures/releases/latest)
— so `releases/latest/download/manifest.json` always resolves the most recent
build. Download what you need, or build locally (below).

Each release is self-contained: a CI guard
([`validate_release.py`](.github/scripts/validate_release.py)) fails the publish
unless **every** asset carries that build's SHA and every image has a
`manifest.json` entry, so a release can't mix SHAs or ship a fixture the
manifest doesn't describe. Resolve the floating "latest" via GitHub's pointer
(`releases/latest/download/...`) or pin a specific build by its SHA tag (e.g.
`gh release download <sha>`) for a frozen reference. There is no rolling tag
literally named `latest`; the only "latest" is GitHub's own newest-release
pointer.

## Manifest

Each release includes `manifest.json`: an array with one entry per fixture, so a
client can build its test registry instead of hardcoding fixture rows. Fields:

| Field | Meaning |
| --- | --- |
| `artifact` | The fixture's filename in the release. |
| `target`, `config` | e.g. `native_sim`, `serial_buf256`. |
| `zephyr_version` | The Zephyr release the fixture was built at, as in its artifact name (e.g. `4.5.0`). Each fixture has one entry per release it builds at. |
| `transport` | `serial`, `serial_raw`, `shell`, `udp`, or `bt`. |
| `ip_family` | `ipv4` / `ipv6` for UDP, else `null`. |
| `buf_size`, `buf_count` | The **app** SMP server's `CONFIG_MCUMGR_TRANSPORT_NETBUF_*`. |
| `recovery_buf_size`, `recovery_buf_count` | What the **bootloader's** serial-recovery server advertises via the MCUmgr params command (`CONFIG_BOOT_SERIAL_MAX_RECEIVE_SIZE`, a decoded ceiling, and always `1`) — what a client reads *while in recovery*, distinct from the app `buf_size`. `null` unless the image is a serial-recovery build with `CONFIG_BOOT_MGMT_MCUMGR_PARAMS=y`. |
| `line_length_max` | Max serial frame line the server accepts (`null` for non-serial). |
| `udp_port` | UDP listen port (`null` for non-UDP). |
| `groups` | Enabled MCUmgr command groups, e.g. `["os","stat","fs","enum"]`. |
| `mcuboot`, `serial_recovery` | Whether the image carries MCUboot / is a recovery image. |
| `mcuboot_mode` | The MCUboot mode the app was built for, from its `CONFIG_MCUBOOT_BOOTLOADER_MODE_*` (e.g. `ram_load`, `ram_load_with_revert`, `swap_using_offset`, `direct_xip_with_revert`); `null` without MCUboot. |
| `updateable_images` | The app's `CONFIG_UPDATEABLE_IMAGE_NUMBER`. Above 1, the app's upload `image` field is an image index. |
| `img_direct_upload` | The app's `CONFIG_MCUMGR_GRP_IMG_DIRECT_UPLOAD`: its upload `image` field is a slot + 1. |
| `recovery_direct_image_upload`, `recovery_image_state` | MCUboot's `CONFIG_MCUBOOT_SERIAL_DIRECT_IMAGE_UPLOAD` (recovery's `image` field names a slot, 2 = slot1) and `CONFIG_BOOT_SERIAL_IMG_GRP_IMAGE_STATE` (recovery serves image state read and write). |
| `run` | Launch command for native_sim (`null` otherwise). |
| `qemu_cmd` | QEMU launch command for emulated targets, with `<PORT>` to fill in (`null` otherwise). For the mps2 `serial_recovery*` fixtures uart1 (the log) is `-serial null`, and the fixtures that boot straight into the app carry a second `-device loader` with the slot0 preload (`.signed.bin`, or `.signed.confirmed.bin` in the revert modes). |

## Use a fixture

**Serial (native_sim)** prints its PTY path on boot:

```console
$ ./zephyr_*_native_sim_serial.exe
uart connected to pseudotty: /dev/pts/N
$ smpmgr --port /dev/pts/N os echo hello
```

**UDP (native_sim)** binds a host socket and logs readiness:

```console
$ ./zephyr_*_native_sim_udp.exe &
[...] <inf> smp_udp: Started (IPv4)        # udp6 fixtures log "(IPv6)"
$ smpmgr --ip 127.0.0.1 os echo hello      # udp6: --ip ::1
```

**QEMU** boots the image with its console UART on a chardev. For fragmented SMP
use a TCP socket (QEMU's emulated UART holds a frame's final byte over a PTY,
stalling reassembly) — this is the `qemu_cmd` form in the manifest, which
smpclient mirrors:

```console
$ qemu-system-arm -cpu cortex-m0 -machine microbit -nographic \
    -chardev socket,id=con,host=127.0.0.1,port=5555,server=on,wait=off \
    -serial chardev:con -monitor none \
    -device loader,file=zephyr_*_qemu_cortex_m0_serial.merged.hex
# connect your SMP client to 127.0.0.1:5555
```

For quick one-off commands a PTY works too:

```console
$ qemu-system-arm -cpu cortex-m0 -machine microbit -nographic \
    -chardev pty,id=con -serial chardev:con -monitor none \
    -device loader,file=zephyr_*_qemu_cortex_m0_serial.merged.hex
char device redirected to /dev/pts/N
$ smpmgr --port /dev/pts/N image state-read
```

**Do-it-all `serial_recovery` (mps2)** boots straight into the full app with two
loaders: MCUboot's code-only `.hex`, plus the signed app dropped directly into
slot0's flash-simulator backing store at SRAM `0x20050000`. uart0 is the SMP
transport (a TCP socket again, for fragmented SMP) and uart1 is the
console/boot/app log — QEMU maps the first `-serial` to uart0 and the second to
uart1:

```console
$ qemu-system-arm -cpu cortex-m3 -machine mps2-an385 -nographic \
    -chardev socket,id=smp,host=127.0.0.1,port=5555,server=on,wait=off \
    -serial chardev:smp \                                              # uart0 = SMP
    -serial file:/tmp/da_uart1.log \                                   # uart1 = console/log
    -monitor none \
    -device loader,file=zephyr_*_mps2_serial_recovery.hex \
    -device loader,file=zephyr_*_mps2_serial_recovery.signed.bin,addr=0x20050000
# connect your SMP client to 127.0.0.1:5555 — the app serves every group incl. img
```

Send `os reset boot_mode=1` (retained boot mode) to re-enter MCUboot serial
recovery. Recovery's uploads go to slot0, which QEMU re-copies from the preload
at the next reset (see [the loader note](#qemus-loader-re-copies-a-preload-on-every-reset)).

**Swap fixtures (mps2)** start in serial recovery with empty slots. Install the
app with a recovery upload of `.signed.bin` to `image` 0 (for
`serial_recovery_swap_2_images`, also to `image` 3), then reset; the manifest's
`qemu_cmd` launches them with MCUboot's `.hex` alone.

## Build locally

```bash
west twister -T apps --build-only -p native_sim -p qemu_cortex_m0 -p nrf52840dk/nrf52840
```

native_sim builds 32-bit; install `gcc-multilib` first.
