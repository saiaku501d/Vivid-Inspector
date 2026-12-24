# Third-party notices

Vivid Inspector is released under the MIT License (`LICENSE.txt`). Its builds include the
following components, which keep their own licences.

## Qt for Python (PySide6, Shiboken6) and Qt 6

Copyright (C) The Qt Company Ltd. and other contributors.
Used under the GNU Lesser General Public License version 3 (`licenses/LGPL-3.0.txt`,
which builds on `licenses/GPL-3.0.txt`).

The libraries are used unmodified and are loaded dynamically from the `_internal` folder
(`_internal/PySide6`, `_internal/shiboken6`), so they can be replaced with other compatible
versions.

The source code is available from the Qt Project:

* Qt for Python: https://code.qt.io/cgit/pyside/pyside-setup.git and
  https://download.qt.io/official_releases/QtForPython/
* Qt: https://download.qt.io/official_releases/qt/

Qt itself contains third-party components (such as libpng, zlib, FreeType and HarfBuzz)
under their own licences; see https://doc.qt.io/qt-6/licenses-used-in-qt.html.

## Python

Copyright (C) Python Software Foundation. Used under the PSF License Agreement
(`licenses/Python-LICENSE.txt` in builds).

## PyInstaller

The executable's bootloader comes from PyInstaller, which is licensed under the GPL v2 with
an exception that allows distributing the built program under any licence.
