# Project architecture

[Русский](../ru/architecture.md) · [Home](../../README.en.md) · [User guide](guide.md) · [Build instructions](build.md)

FlashOS has two independent runtimes in one repository: a bootable Linux environment and a Windows USB installer.

On USB boot, Ventoy and Debian boot components start Linux. The live system reads `filesystem.squashfs` with a temporary RAM overlay. Drivers, ALSA, PipeWire/WirePlumber and UCM profiles provide audio access. The Python menu uses RHVoice or eSpeak NG. The main graphical menu uses Tk/Xorg; the terminal uses GTK 3/VTE. A talking text fallback is available without the graphical terminal.

`launch.py` starts Xorg and the menu under `flashos.service`. A graphics failure or startup timeout exits the service; systemd stops its entire control group and resets the virtual console before restarting in text mode. `KillMode=control-group` covers Xorg and client processes even in separate process groups. If earlier processes remain in the service group, startup does not begin new disk operations.

`speech.py` runs speech on a separate thread; the default voice is Elena RHVoice. F7 stops the current utterance without cancelling the selected action or job. `interface.UI.speak_wait` handles keys during introductory announcements: Enter, Space and F7 interrupt only speech, while navigation is passed to the next menu. Skipping an announcement cannot accept a confirmation. ISO selection and application launch use asynchronous announcements, so handoff does not depend on the spoken name's length.

The terminal in Tools runs as root in the live root, independently of `store.ext4`. `terminal.py` prepares temporary interactive Bash settings and launches `terminal_window.py`. GTK/VTE creates a real PTY; Bash supplies history and completion, while signals and interactive programs use normal terminal mechanisms. When HOME is missing or empty, `ShellSession.environment()` obtains the current UID’s home directory from passwd; an explicitly supplied value is retained. Prompt formatting checks for a nonempty HOME before abbreviating a path with `~`, including after manual environment changes inside Bash. Readline reports only submitted shell commands; hidden program input does not enter that metadata. Bash history and session files stay in RAM; launched programs may save their own files.

`terminal_window.py` handles the window, visible-screen and history-line reading, input echo, pasting and confirmations. `terminal_speech.py` compares screen snapshots and manages a bounded speech queue with an omission notice. Character echo is separate from automatic reading: edited command rows and prompts are excluded from repeated output. The prompt is read once by default. `terminal_preferences.py` validates and persists only preferences in `flashos/terminal.json` on FLASHBOOT; terminal contents are not written there. `terminal_help.py` supplies shared help for the window and menu. Speech uses `speech.py` and the current FlashOS voice. In the live system a transient `flashos-terminal-*.service` is bound to `flashos.service` through `BindsTo`; closing stops its control group, including Bash child processes. `KillMode=control-group`, `TimeoutStopSec=5s` and `SendSIGKILL=yes` define session cleanup. [Terminal controls and limits](guide.md#spoken-system-terminal).

The catalog is built from `iso`. A choice is stored as a one-time job on FLASHBOOT. After restart, Ventoy's configuration reads and clears it, then boots the ISO. This accounts for the restart and the need to reselect USB on some BIOS machines. Signed EFI files are separate from the modified GRUB configuration.

Applications use a separate Debian root inside `flashos/applications/store.ext4` on the main USB partition (`DATA_USB` in code). A verified `/opt/flashos/app-runtime.tar.xz` seeds it; application files and dpkg state are separate from the live root, while the kernel and hardware drivers are shared. Package installation takes place in this root; external applications run as UID 1000. This is a separate package-installation environment rather than a VM.

`store.py` implements spoken tabs and change-plan review; `store_storage.py` validates the boot medium and manages file allocation and loop mounts; `store_packages.py` handles signed APT indexes, dependencies, reviewed versions and result verification. User settings live inside the image. An external session runs Openbox, Orca and the application as UID 1000; `store_launch.py` and `store_session.py` manage exit and Ctrl+Alt+Escape return. Application AT-SPI support determines window accessibility.

Utilities follows Applications and uses `utilities.py` for a spoken menu of fixed settings. `store_preferences.py` changes only permitted GSettings keys and matching GTK preferences as UID 1000 through a separate D-Bus session. Scale, contrast, animations and cursor size persist in the USB image user profile; confirmed reset preserves other keys and Orca files. The utility keeps screen-reader accessibility enabled. The next external session receives saved preferences; other applications may use their own settings.

`pointer_settings.py` defines validated portable preferences, XInput device parsing and libinput capability checks. Values persist under `pointer` in the shared `flashos/settings.json` on FLASHBOOT without transient XInput IDs. The graphical menu applies them at startup; a background monitor re-enumerates attached pointers without blocking input. Property readback checks changes, with errors exposed by the device/application report. Keyboards and XTEST are excluded; physical devices are not disabled. A custom Xcursor provides menu size and outlines, XFixes controls visibility, and external windows may draw their own cursors. Ctrl+Alt+P in the menu restores and saves visibility.

`orca_settings.py` reads and atomically writes Orca's native `user-settings.conf` JSON file inside the `store.ext4` user profile. That file is the single source of speech preferences. In follow mode, `store_launch.py` passes current FlashOS values through the UID-1000-readable RAM file `speech-defaults.json`; startup changes only speech in the selected starting profile. A snapshot of the last applied speech detects edits made through Orca's own preferences window and preserves them instead of applying another automatic update. Only the exact old FlashOS default profile is migrated; other profiles and preferences remain intact. Manual choices in Utilities save independent speech. Rate, pitch and volume scales map to ACSS for the installed Orca version.

The application runtime contains the same RHVoice, five voice datasets and eSpeak NG as the live system. `store_storage.py` also binds the RHVoice module and data read-only into older stores; shared libraries and SONAME aliases live in `/run/flashos-rhvoice-libs`. A fixed `LD_LIBRARY_PATH` is applied only to Speech Dispatcher, preserving user libraries on USB. `store_session.py` registers both `rhvoice` and `espeak-ng` and starts Orca with its saved profile. Utilities preview uses a separate unprivileged PipeWire Pulse/Speech Dispatcher session, applies the voice through the actual `orca.speechdispatcherfactory` and checks the speech-end event; Escape stops that preview session.

NetworkManager 1.52.1 manages networking through `nmcli` and the system D-Bus. `network_settings.py` provides the spoken editor; `network_profiles.py` validates IPv4/IPv6, DNS, routes, Wi-Fi and proxies. Persistent profiles are in `flashos/network/profiles.json` on the FAT32 FLASHBOOT partition; this JSON contains no secrets. Matching uses a hashed machine identifier and the adapter's permanent MAC rather than an interface name. Unknown machines or replacement adapters skip automatic application. Portable Wi-Fi with automatic IP permits manual use; a newly bound copy has a separate identifier and disabled autoconnect. At most one automatic profile is saved per machine and adapter. Moving the same PC to another wired network requires suitable settings: machine identity does not identify the attached LAN.

`network_secrets.py` stores Wi-Fi and proxy passwords in `flashos/network/secrets.bin`: AES-256-GCM with a fresh random nonce, and a key derived from a shared password using salted scrypt with a fixed cost of about 128 MiB RAM. Protection does not rely on FAT32 permissions. The master password is never written; unlocked contents stay in session memory. File size, format, authenticated ciphertext and write conflicts are checked; atomic replacement requests a flush to the medium. Save errors reach the UI. Passwords are excluded from reports and command arguments.

`network_runtime.py` creates temporary NetworkManager connections with `save no` and native autoconnect disabled. Before switching it checkpoints only the selected adapter. Assigned addresses are checked; manual application waits up to 60 seconds for confirmation. Cancellation, failure or timeout restores the previous connection, including when the menu process exits. Confirmation removes the checkpoint and writes active-profile metadata only to `/run`, checked against actual connection UUID and adapter. On reboot FlashOS explicitly selects a matching saved profile; locked secrets are skipped. Quick DHCP creates a separate automatic IP connection rather than selecting an arbitrary old static connection.

Startup makes at most three attempts with matching saved profiles and stops after the first successful connection, establishing at most one connection automatically per boot. Other profiles are connected manually. If multiple automatic profiles ambiguously match the same adapter, startup skips that adapter.

`network_proxy.py` hands a confirmed active profile's proxy to the store through an APT configuration in RAM and a read-only bind mount. New external sessions receive proxy environment variables through a RAM file read by UID 1000. Passwords are neither written to the USB application root nor passed through argv. Applications can ignore these variables; diagnostics make direct requests. PAC/WPAD and corporate 802.1X/EAP editing are outside this interface.

Tools share job handling for device selection, preconditions, speech, logs, cancellation and result parsing. A successful command is not treated as proof of complete hardware health. Recovery writes are separate from read-only diagnostics.

The installer uses PySide6/Qt Widgets. Discovery and writing run separately from the UI. Device properties are checked again before a destructive operation. SHA256 validates the embedded payload, ACLs protect the working directory and a Windows Job Object contains writer subprocesses. Completion includes file, partition and boot-structure verification. See `installer/model.py`, `backend.py`, `secure_run.py`, `disk_lease.py`, `process_group.py`, `engine.ps1` and `boot_verify.py`.

`tools/Build-Installer.ps1` prepares public documentation, builds the payload from the completed `dist` tree and compiles the application with Nuitka. `tools/build-installer-payload.py` streams large system files into ZIP64, deduplicating objects by SHA256; the manifest digest and writer from `engine.ps1` are pinned in generated `installer/_release.py`. In `onefile` mode, `tools/append-installer-payload.py` streams the ZIP onto the small EXE outside the mapped PE image. The resulting `release/FlashOS-Setup.exe` contains the application, system files, documentation and licenses; the final file is replaced atomically. Public-documentation changes require a new payload and EXE build. [Build procedure](build.md#windows-exe).

| Directory | Contents |
| --- | --- |
| `src` | Menu, speech, terminal, ISO catalog, diagnostics, recovery and application store |
| `installer` | Qt GUI, USB discovery, writing and verification |
| `boot` | systemd, audio and boot configuration |
| `build` | Debian provisioning and system image build |
| `tools` | Packaging, virtual machines and checks |
| `tests` | Unit and guest-system tests |
| `docs/ru`, `docs/en` | Documentation |
| `metadata`, `licenses` | Versions, checksums and third-party notices |

Generated `dist` files, EXEs, private reports, backups and downloads stay outside Git history. GitHub Releases provide only the EXE. Project source, documentation, versions and checksums remain in Git. The [source guide](sources.md) explains how to obtain project and third-party source; `metadata/source-archives.json` retains inventories of historical local packages.


## Handing focus to a desktop application

`store_launch.py` creates a private session directory and `menu-hold`. `store_session.py` starts Openbox, PipeWire Pulse and Speech Dispatcher inside the application environment. It writes `session-ready` after audio readiness and accessibility setup. While the menu is visible Escape cancels startup. The wait is limited to 120 seconds.

FlashOS then stops its speech, hides its window and releases `menu-hold`. The session starts Orca and then the launcher. Service readiness cannot guarantee that an app exposes AT-SPI names. The app uses a separate UID with shared X11. On exit FlashOS cleans up the service group and restores menu focus. It requests revocation of new X11 connections even when service shutdown fails and retries a failed revocation before another launch. Existing clients require process termination.

## Accessibility design references

Separate character, word and navigation echo follows the model in [Orca echo preferences](https://help.gnome.org/orca/preferences_key_echo.html). Independent controls for typing and console changes follow the approach documented in the [NVDA user guide](https://download.nvaccess.org/documentation/userGuide.html). FlashOS implements its own GTK/VTE speech; it does not claim every feature of either screen reader.

Mouse and touchpad configuration uses capabilities exposed by the Xorg driver through XInput properties. The [libinput configuration documentation](https://wayland.freedesktop.org/libinput/doc/latest/configuration.html) describes those options and device capability checks. These references explain design choices; they are not FlashOS hardware test results.
