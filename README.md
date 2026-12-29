# sd-forge-preview-buttons-neo

Extension for Stable Diffusion WebUI Forge Neo. It adds three buttons to the button row under the preview (txt2img and img2img):

- 👁️ **Hide / show** the current image (only in the browser, the image is not changed).
- ↗️ **Open** the selected image file with a program of your choice (set the path in the settings, e.g. `C:\Program Files\XnViewMP\xnviewmp.exe`).
- 🗑️ **Delete** the selected image file from the disk, together with files of the same name ending in `.txt` or `.csv`. The files go to the recycle bin if `send2trash` is installed. Not possible while an image is being generated.

For hiding the preview, I recommend the much sexier extension [sd-forge-safepreview](https://github.com/CjBloodZ/sd-forge-safepreview) by CjBloodZ.

## Settings

Under **Settings > Preview Buttons** each button can be switched on or off, and the program and its parameters for the ↗️ button are set. The program is started as `program parameters imagefile`, e.g. `xnviewmp.exe -show -max image.png`. Click **Apply settings** and then **Reload UI** for the change to take effect.

## 📦 Installation

1. Open Forge Neo
2. Go to Extensions → Install from URL
3. GitHub Repository URL -> Paste this:
   ```
   https://github.com/Git-Maniac/sd-forge-preview-buttons-neo
   ```
4. Click Install and reload the WebUI
