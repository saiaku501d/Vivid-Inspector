# VIVID INSPECTOR

> 🤖 **Vibe Coding Project:** This project was created entirely using AI-generated code

Vivid Inspector is a desktop tool designed for managing and comparing unpacked game assets. It organizes files into a convenient virtual tree, tracks changes between different versions, and provides powerful filtering and export capabilities.

![UI and functionality demonstration](app1.png)

## Feedback
* [Telegram](https://t.me/name26626/20)

## How to download and run
1. Go to [Releases](https://github.com/saiaku501d/Vivid-Inspector/releases)
2. Download the latest version
3. Unzip the archive and run it (VividInspector.exe) 

## Key Features
* **Flexible Analysis**: Work with single directories or compare two asset versions (automatically detects Added, Deleted, Common, and Renamed files).
* **Responsive on Large Folders**: The analysis runs in the background with a progress bar and can be cancelled. Only files whose size matches a file on the other side are read to detect renames. Their hashes are cached in `hash_cache.json` next to the settings, so repeated analyses do not read unchanged files again. Searching for renamed files can be turned off per context; renamed files then show as deleted plus added. The summary shows how long the analysis took and how many hashes came from the cache.
* **Smart Virtual Tree**: Generates an intuitive hierarchical view based on file name prefixes. Files are matched by name across folders; when several files share a name, they are shown with their relative path.
* **Naming Rules per Context**: The ⚙️ button next to a context sets how names are split into groups: separators (`_`, `-`, `.`, space or others), splitting at capital letters, maximum depth, stop words, stopping at frame numbers and short parts, trimming the end of parts (`IdleA2` → `Idle`) and ignoring letter case. A live preview shows how the current files would be grouped. The defaults keep the original behaviour (`_`, e.g. `spr_hero_idle_0.png` → `spr` / `hero` / `idle`).
* **Powerful Filtering**: Toggle file categories on the fly and use customizable Include/Exclude text filters to focus on what matters. Each context keeps its own text filters; the 📤/📥 JSON buttons copy them to another one.
* **Seamless Workflow**: 
    * **Quick Preview**: Double-click files to open them with your default system viewer.
    * **Gallery**: Thumbnails of the files under the selected tree groups (or of every file in the tree when nothing is selected), framed in the status colour. Select several groups with Ctrl/Shift; change the thumbnail size with the slider. Thumbnails load in the background, only for what is on screen.
    * **Context Menus**: Right-click to instantly add file names to your filter lists.
    * **Copying**: Ctrl+C copies the selected tree items as full names (a group gives its prefix, e.g. `spr_weapon`), or the selected gallery files' names, one per line.
    * **Easy Export**: Copy lists to the clipboard or export specific assets to disk while preserving the structure.
* **Version Management**: Organize your work with profiles and manage multiple version paths with support for recursive directory scanning.
* **Moved Folders**: If a version's folder is missing, the error names the version and its path and offers to change the path. The ✏️ button next to a version edits its name and folder.

## Development
1. Create a virtual environment and install the dependencies: `pip install -r requirements-dev.txt`
2. Run the app: `python main.py`
3. Run the tests: `python -m pytest`

### Building the app
1. Install the build dependencies: `pip install -r requirements-build.txt`
2. Build: `pyinstaller --noconfirm VividInspector.spec`
3. The app is in `dist/VividInspector` (`VividInspector.exe` on Windows); zip that folder to share it.

GitHub Actions runs the tests on Windows and Linux for every pull request and builds the Windows app. Pushing a tag such as `v2026.12.24` also publishes a release with `VividInspector-windows.zip`; the build can also be started by hand from the Actions tab.

## License
The source code is released under the [MIT License](LICENSE).

Builds include Qt for Python (PySide6) under the LGPL v3 and other third-party components; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
