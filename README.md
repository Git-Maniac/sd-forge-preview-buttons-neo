# sd-forge-preview-buttons-neo

Extension for Stable Diffusion WebUI Forge Neo. It adds two buttons to the button row under the preview (txt2img and img2img):

- 👁️ **Hide / show** the current image (only in the browser, the image is not changed).
- 🗑️ **Delete** the selected image file from the disk, together with files of the same name ending in `.txt` or `.csv`. The files go to the recycle bin if `send2trash` is installed. Not possible while an image is being generated.

## Install

Go to the `extensions` folder of the WebUI and run:

```
git clone https://github.com/Git-Maniac/sd-forge-preview-buttons-neo.git
```

Then restart the WebUI.

## Update

Go to the folder of the extension and run:

```
git pull
```
