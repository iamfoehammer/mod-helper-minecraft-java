# Minecraft Mod Pack Merger

A standalone Windows tool that compares your server pack mods with your CurseForge client instance mods, shows the differences, and creates a merged mod folder with exactly the mods you want.

## Download

Head to the [**Releases**](../../releases/latest) page and download **`MinecraftModPackMerger.exe`** — no installation required.

> **Windows SmartScreen:** Since this is an unsigned community tool, Windows may show a "Windows protected your PC" warning the first time you run it. Click **More info** then **Run anyway** to proceed.

## How It Works

1. **Select your server pack folder** — the extracted server pack from CurseForge (must contain a `mods` subfolder).
2. **Select your client instance mods folder** — usually found at `...\curseforge\minecraft\Instances\<pack>\mods`.
3. **Review the comparison** — the tool shows which mods are shared and which are client-only, organised into categories:
   - Performance Mods (Sodium, Lithium, Iris, etc.)
   - Client-Side Enhancements (JEI, minimaps, tooltips, etc.)
   - Storage & Utilities
   - Adventure & Content Mods
   - Fun / Cosmetic Additions
4. **Pick which client-only mods to keep** — all are selected by default; uncheck any you don't want.
5. **Create the merged pack** — the tool copies everything to a new folder, ready to drop into your instance.

## Output

The merged folder contains:

```
Merged_ModPack/
  mods/             <- all server mods + your selected client mods
  merge_manifest.txt
  comparison_report.txt
  creation_log.txt
```

## Requirements

- Windows 10 or 11
- That's it — Python is **not** required to run the `.exe`

## Building from Source

If you want to build the `.exe` yourself:

1. Install [Python 3.10+](https://www.python.org/downloads/)
2. Clone this repo
3. Run the build script:
   ```
   build.bat
   ```
   Or manually:
   ```
   pip install pyinstaller
   python -m PyInstaller --onefile --windowed --name MinecraftModPackMerger --clean mod_pack_merger.py
   ```
4. The executable will be at `dist\MinecraftModPackMerger.exe`

## Development

Run directly with Python during development:

```
python mod_pack_merger.py
```

## License

MIT
