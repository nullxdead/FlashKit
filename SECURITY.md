# Security policy

Use GitHub private vulnerability reporting once enabled. Never post credentials, personal filenames, disk serials, or full logs in public. Include the build, platform, affected code path and a file-backed reproduction.

The GUI refuses root. UDisks2 and system Polkit policy control device authorization. No custom password dialog or policy override is installed. Discovery filters by bus and system hints. Preflight checks mount points, configuration, dependent devices, swap and source identities. The exclusive device handle is checked using block size, disk sequence and device number before writing. In a sandbox the host UDisks2 inventory and kernel exclusive-open checks are particularly important. An application cannot identify every offline OS or firmware configuration. Disconnect valuable removable disks.

Use trusted ISO files. Archive extraction and image parsers run as the desktop user. Do not use the utility to inspect adversarial images. Review shell-free subprocess calls and private staging directory behavior on each packaging target. History contains local paths. Review exported logs before sharing.

Store signing keys and publishing credentials only in protected release infrastructure. Never commit keys or include them in archives. Require manual review of tag builds and restrict access to the beta environment.
