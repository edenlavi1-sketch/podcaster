# Licences and third-party notices

## This repository
Podcaster's own code, prompts and documents are under the MIT License (`LICENSE`).
Two third-party files live in the repository, each under its own licence:

| File | What | Licence |
|---|---|---|
| `app/ui/qrcode.js` | QR Code Generator for JavaScript, Copyright (c) 2009 Kazuhiko Arase (http://www.d-project.com/) | MIT, text below |
| `tools/common_words.txt` | The 20,000 most common words of SymSpell's `frequency_dictionary_en_82_765.txt`, Copyright (c) 2021 Wolf Garbe, Copyright (c) 2025 mmb L | MIT, text in the file's header |

"QR Code" is a registered trademark of DENSO WAVE INCORPORATED.

### MIT License (qrcode.js)
```
Copyright (c) 2009 Kazuhiko Arase

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## The Windows app (the folder `app/build_app.py` makes)
The app bundles other programs beside Podcaster's code. Because it includes PyMuPDF (AGPL-3.0), **the app as a whole is
distributed under the GNU Affero General Public License v3** (`licenses/AGPL-3.0.txt`). Its complete source is this repository, at
the commit named in the app's `build-info.json` ("source"). Podcaster's own code stays MIT, which the AGPL allows.

| Part | Licence | Source |
|---|---|---|
| CPython (embeddable) | PSF License (`python/LICENSE.txt` in the app) | https://www.python.org/downloads/source/ |
| Microsoft Visual C++ runtime DLLs | Microsoft's redistributable licence | https://aka.ms/vs/17/release/vc_redist.x64.exe |
| PyMuPDF | AGPL-3.0 | https://github.com/pymupdf/PyMuPDF |
| opencv-python-headless | Apache-2.0 (OpenCV); wheel scripts MIT | https://github.com/opencv/opencv-python |
| numpy | BSD-3-Clause | https://github.com/numpy/numpy |
| symspellpy | MIT | https://github.com/mammothb/symspellpy |
| python-docx | MIT | https://github.com/python-openxml/python-docx |
| lxml | BSD-3-Clause | https://github.com/lxml/lxml |
| typing_extensions | PSF-2.0 | https://github.com/python/typing_extensions |
| imageio-ffmpeg | BSD-2-Clause | https://github.com/imageio/imageio-ffmpeg |
| velopack (Python package) | MIT | https://github.com/velopack/velopack |
| FFmpeg (the binary inside imageio-ffmpeg) | GPL-3.0 (`licenses/GPL-3.0.txt`) | https://ffmpeg.org/download.html (the version is in the binary's file name, listed in the app's `THIRD-PARTY-NOTICES.txt`) |
| Tesseract OCR 5.5 + tessdata (eng, heb) | Apache-2.0 | https://github.com/tesseract-ocr/tesseract |
| `uv.exe`, `Podcaster.exe` | MIT (this repository, `app/launchers/`) | this repository |
| `Podcaster-Setup.exe`, `Update.exe` (the installer and updater, made by Velopack's `vpk`) | MIT | https://github.com/velopack/velopack |

Each Python package's own licence text is kept in its `*.dist-info` folder inside the app; Tesseract's beside it.

## Downloaded only when the user asks (never in the repository or the app)
The app's "Extra tools" shows each licence before downloading, and the user accepts it by choosing the tool.
| Tool | Licence |
|---|---|
| audio.cpp | Apache-2.0 |
| CrisperWhisper model | nyra health Non-Commercial Research License: personal study only |
| Canary model | CC BY 4.0 (NVIDIA) |

## Online services
- Audio is made by Google's Gemini API with the user's own key, under Google's terms for that key.
- The setup page can play Google Cloud's public YouTube video on getting a Gemini key (embedded, not copied).

## Quotations
Tests and examples contain short quotations from published works, to exercise the text tools. Their copyright stays with
their authors.
