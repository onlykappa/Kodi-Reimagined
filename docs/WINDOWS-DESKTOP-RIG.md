# Desktop interaction evidence — 2026-12-09

Evidence class: Linux desktop Kodi rig, Kodi 21.3 stable (Debian snapshot build
20251108-nogitfound), packaged build-1125 Fuse skin/add-ons. Not Windows runtime,
not a completed Windows UI, not playback evidence. Synthetic empty media filenames
exercise input without accounts or media. Blank tiles are intentional fixtures.

Reused scripts/kodi_rig.py profile preparation, generation verification, RPC and
screenshot functions. The runtime and missing dependencies were unpacked into
user-owned scratch storage because this machine has neither a system package helper
nor sudo. No system installation or iOS source change. An initial newer Debian
binary required newer glibc; the archived Kodi 21.3 build resolved this. Initial
startup preceded finished profile preparation and read default settings; stopped,
completed preparation, configured only the isolated profile, restarted and verified
Kodi 21.3 over JSON-RPC. Existing rig first-start enabling/restart then loaded Fuse.

## Passing bounded checks

scripts/windows_desktop_rig.py replays actual XTest mouse/keyboard events against
the running rig and writes native screenshots plus a JSON report. All six checks
pass (reports/windows-desktop-rig.json):

- Right-click opens Kodi's context menu after staging the Windows-only desktop.xml
  keymap and reloading keymaps. Kodi's default mapping did not provide the required
  context behavior in this rig. No iOS keymap was changed.
- Left-click on the menu's close control dismisses it; Kodi reports inactive.
- Right-arrow input advances focus to fixture 04.
- Twelve mouse-wheel events advance the row to fixture 19.
- Native windowed mode at 1280x720 reports Windowed and matching dimensions.
- Native fullscreen mode reports screen:1920x1080 and matching dimensions.

Mode checks use Kodi's native videoscreen.screenmode setting. Geometry alone on
bare Xvfb was insufficient: a window could fill the display while Kodi still
reported Windowed. A window-manager focus/hotkey attempt did not prove a mode
change; final checks assert Kodi's own mode and dimensions. A stale window ID
caused an initial screenshot failure after mode switching; the reproducer queries
the current window ID before a window-only capture. No screenshot was resized or
retouched. Screenshots remain outside Git, per UI evidence policy.

Run against a prepared 1920x1080 rig:
`KODI_RIG_HOME=/path/to/rig python3 -B scripts/windows_desktop_rig.py`.
Needs existing Kodi rig dependencies plus xdotool and ImageMagick. Test writes its
Windows keymap and synthetic directory only into the isolated rig profile.

## Unresolved application acceptance

Opening custom Library Status in landscape fails with "XML File for Window is
missing". Its generated window belongs to the portrait resolution folder; the
landscape resolver cannot find it. Rig generation verification passes afterwards,
but that does not supply a desktop implementation of this custom page. Keep this
failure open until a Windows-only landscape adapter exists. Do not copy or stretch
portrait XML and call it desktop parity.

This run does not test left-click playback, watch-choice flows, drag/drop, every
custom page, DPI scaling, Windows input events or native Windows window management.
Desktop requirement as a whole remains incomplete. Windows-only changes are the
keymap and reproducer; shared/iOS code is consumed unchanged.
