# Lorn’s Lure free camera for Linux

Fly the gameplay camera through level geometry in the native Linux Steam build of *Lorn’s Lure*. The player stays where you activated free camera. Toggle it off in open space to teleport the player and resume playing with the same eye position you reached in free camera.
## AI disclosure

All code and documentation for this mod were created with Astra 6.2 Medium.

## Install and undo

Quit the game. From the repository directory, run the installer with Python 3.8 or later.

```sh
python3 lorns_noclip.py install
```

Launch the game through Steam. During gameplay, press the top-row **1** key.

| Control | Action |
| --- | --- |
| 1 (top row) | Enter free camera or teleport to its destination |
| Mouse | Look around |
| W / S | Fly forward or backward along the view direction |
| A / D | Strafe left or right |
| Space / Left Ctrl | Rise or descend along the world vertical axis |
| Left Shift | Increase speed from 12 to 40 game units per second on a single axis |

To uninstall, quit the game and run:

```sh
python3 lorns_noclip.py undo
```

The default target is `~/.local/share/Steam/steamapps/common/Lorn's Lure/LornsLureLinux_Data/Managed/Assembly-CSharp.dll`. For a custom Steam library or Flatpak installation, open the game's local files from Steam and locate `LornsLureLinux_Data/Managed/Assembly-CSharp.dll`. Pass its full path to either command with `--assembly "/path/to/Assembly-CSharp.dll"`. The script uses only the Python standard library.

## Compatibility and recovery

The installer checks the original DLL’s SHA-256 and creates a sibling backup named `Assembly-CSharp.dll.pre-noclip` before replacing the assembly. Keep the backup for upgrades and rollback. Both commands can be repeated. A Steam update that changes the assembly requires a new compatibility check because the patch uses build-specific metadata tokens and offsets.

| Assembly | SHA-256 |
| --- | --- |
| Supported original | `63b704e2b67cf200ec11dc97bd88b71f6ed0f98ecbdb89b8f786f435a13df726` |
| Previous free-camera build | `aab7e3ab01327e9ca65ee3928246ec62fab4a13a630c87037117f282ed0997bc` |
| Previous Alt+N teleport build | `2885e738ee3c8b6c60b5b1e4de2752a96b430f3aba2c7dcc61cd4cd2d39e4c7e` |
| Top-row 1 teleport build | `ff811f9b50fc4281d0b9260acaf02efc8afa75e3f13b4086c45c9075b4940d1e` |

## Platform support

The installer targets the native Linux build distributed through Steam. Windows support is pending.

