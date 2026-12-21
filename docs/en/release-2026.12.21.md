# FlashOS 2026.12.21.1 · 21 December 2026

[GitHub release](https://github.com/andreykadelite/flashos-voiceboot/releases/tag/v2026.12.21.1-installer-1.0.12) · [Installation](installer.md) · [Guide](guide.md) · [Checks](testing.md) · [Audit in Russian](../ru/audit-2026-12-21.md) · [Русский](../ru/release-2026.12.21.md)

**[Download FlashOS-Setup.exe](https://github.com/andreykadelite/flashos-voiceboot/releases/download/v2026.12.21.1-installer-1.0.12/FlashOS-Setup.exe)** · Installer 1.0.12 for 64-bit Windows 10 (1809 or later) and Windows 11.

**Installation erases all partitions and files on the selected USB drive.** Before reinstalling, copy your ISOs, documents, backups, settings and `flashos/applications/store.ext4` to another drive.

## What’s new

- **Long menu items.** Press **F9** to read the full title and description. Use the arrow keys to review the text line by line. Escape returns without activating the item.
- **Menu text and contrast.** Press **F11** to cycle between 100, 125, 150 and 200%. **F12** toggles a yellow highlight on a dark background. FlashOS saves the settings on the USB drive. They are also available under Utilities → FlashOS display.
- **ISO details.** When two files have the same name, press **F3** to hear the path, size and supported boot modes.
- **Launching installed apps.** The app name and elapsed time remain on screen while the desktop starts. Press Escape to cancel during preparation. If session preparation or launch fails, FlashOS returns to the menu and announces the error.

![Main menu with larger text and high contrast](../images/contrast.png)

## Fixes

- The terminal no longer repeats parts of unfinished commands during fast typing, line wrapping or history navigation. It reads output that lacks a trailing newline. **Ctrl+Shift+P** opens speech and terminal preferences.
- Scrolling between clicks no longer activates a different row. Use arrows, Home, End and Delete to edit text within a field.
- The store checks package sources and dependencies before making changes and verifies the outcome.
- The Windows installer continues checking USB drives while confirmation is open. It closes the dialog if it detects a disconnection or replacement and clears the selection if scanning fails.
- Copy and restore operations recheck the device. Image restores also check partition size and verify the result.

## Returning from an application

**Alt+F4** closes the active window. To end the entire app session and return to FlashOS, save your work and press **Ctrl+Alt+Escape**. Speech inside each application depends on the information it exposes to the Orca screen reader.

## Verifying the installer

The installer is unsigned. Run `Get-FileHash .\FlashOS-Setup.exe -Algorithm SHA256` in PowerShell in the download directory and compare the result with the SHA-256 for version 1.0.12.

```text
cd0d7dc8837e64c43de46386a5597eceb88add09997e0dbfc5f3669712e3c0a9
```

QEMU checks covered BIOS, UEFI and UEFI Secure Boot. First boot with Secure Boot may require Ventoy key enrollment before speech starts. The checks did not cover writing a physical USB drive or running the installer on Windows 10.

The offline documentation bundled before publication may refer to a local build. The links and final verification results in this repository apply to the release.
