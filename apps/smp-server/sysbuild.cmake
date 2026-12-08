# Advertise SMP buffer params (MCUmgr OS group, command 6) from serial recovery so
# a client can auto-negotiate serial fragmentation against the bootloader instead
# of being told a size out of band. The reported buf_size is the decoded ceiling
# BOOT_SERIAL_MAX_RECEIVE_SIZE (default 1024), independent of the app's
# CONFIG_MCUMGR_TRANSPORT_NETBUF_SIZE; buf_count is always 1. Requires the default
# BOOT_MAX_LINE_INPUT_LEN = 128, which every recovery fixture keeps.
file(READ ${ZEPHYR_MCUBOOT_MODULE_DIR}/boot/zephyr/Kconfig.serial_recovery mcuboot_serial_recovery_kconfig)
if(TARGET mcuboot AND mcuboot_serial_recovery_kconfig MATCHES "\nconfig BOOT_MGMT_MCUMGR_PARAMS\n")
  set_config_bool(mcuboot CONFIG_BOOT_MGMT_MCUMGR_PARAMS y)
endif()
