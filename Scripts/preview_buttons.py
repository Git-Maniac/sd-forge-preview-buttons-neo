# Adds two buttons to the button row under the preview (txt2img and img2img).
# They sit at the right end of the row, next to the "Create an upscaled version" button.
#
#   👁️  hide / show the image (only in the browser, the image is not changed)
#   ↗️  open the selected image file with an external program (path set in the settings)
#   🗑️  delete the selected image file from the disk (and the .txt / .csv with the same name)
#       (only possible while NO image is being generated)

import os
import shlex
import subprocess

import gradio as gr

from modules import script_callbacks, shared, ui_tempdir
from modules.ui_components import ToolButton

# The new buttons are created right after the LAST button of the row,
# so they land at the right end of the row (inside the same gr.Row).
#   txt2img: the last button is the upscale button (✨)
#   img2img: the last button is "send to extras" (📐)
LAST_BUTTON_OF_TAB = {
    "txt2img_upscale": "txt2img",
    "img2img_send_to_extras": "img2img",
}

# Names of the two settings (Settings > Preview Buttons). Both are on by default.
SETTING_TOGGLE = "preview_buttons_show_toggle"
SETTING_DELETE = "preview_buttons_show_delete"
SETTING_OPEN = "preview_buttons_show_open"
SETTING_OPEN_APP = "preview_buttons_open_app"
SETTING_OPEN_ARGS = "preview_buttons_open_args"

# Files with the same name as the image and one of these endings are deleted together with the image
EXTRA_EXTENSIONS = [".txt", ".csv"]

# Filled by on_after_component: tab name -> gallery component.
# The gallery is created BEFORE the button row, so it is already known when we need it.
GALLERIES = {}

# Runs in the browser. It toggles "visibility: hidden" on the gallery.
# "hidden" (and not "display: none") keeps the space, so the page does not jump.
# The "%s" is replaced by the tab name.
TOGGLE_JS = """
() => {
    const gallery = document.getElementById("%s_gallery");
    if (!gallery) {
        return [];
    }
    if (gallery.style.visibility === "hidden") {
        gallery.style.visibility = "visible";
    } else {
        gallery.style.visibility = "hidden";
    }
    return [];
}
"""

# Runs in the browser before the Python function. It sends the gallery content
# and the number of the selected image (selected_gallery_index is a WebUI function).
DELETE_JS = "(images, placeholder) => [images, selected_gallery_index()]"

# Runs in the browser before the delete function. It asks "Delete this file?".
# If the user clicks Cancel, the index CANCELLED is sent, and Python then does nothing.
# The "%d" is replaced by CANCELLED, so the number exists only in one place.
CONFIRM_DELETE_JS = """
(images, placeholder) => {
    const index = selected_gallery_index();
    // No image selected: no question, Python shows the warning "No image selected."
    if (!images || images.length === 0 || index === null || index < 0) {
        return [images, index];
    }
    if (!confirm("Delete the selected image file (and its .txt / .csv)?")) {
        return [images, %d];
    }
    return [images, index];
}
"""

# This index means "the user clicked Cancel"
CANCELLED = -2


# Shows a message in the browser (a small popup).
def show_warning(text):
    gr.Warning(text)


# Gives the file path of one gallery entry.
# The gallery gives each entry as a tuple (image, caption), the image is a PIL image
# that remembers the file it was loaded from in ".filename".
# (A dictionary with "name" is handled too, in case the gallery type changes.)
def get_path(entry):
    if isinstance(entry, dict):
        path = entry.get("name", "")
    else:
        if isinstance(entry, (tuple, list)):
            entry = entry[0]
        path = getattr(entry, "filename", "")
    return str(path).rsplit("?", 1)[0]


# Gives the real file path of the selected image, or None (after showing a warning).
# Used by the delete button and the open button, so the checks exist only once.
def get_selected_file(images, index):
    if not images or index is None or index < 0 or index >= len(images):
        show_warning("No image selected.")
        return None

    path = get_path(images[index])
    if path == "":
        show_warning("The file of this image is unknown.")
        return None

    # A path in the temp folder is only a copy for the browser, the real file is somewhere else.
    if ui_tempdir.is_gradio_temp_path(path):
        show_warning("This image is only a temporary copy, the saved file was not found.")
        return None

    if not os.path.isfile(path):
        show_warning("File not found: " + path)
        return None

    return path


# Opens the file of the selected image with the program from the settings.
def open_selected_image(images, index):
    app_path = str(getattr(shared.opts, SETTING_OPEN_APP, "")).strip().strip('"')
    if app_path == "":
        show_warning("No program set. Enter its path in Settings > Preview Buttons.")
        return

    if not os.path.isfile(app_path):
        show_warning("Program not found: " + app_path)
        return

    path = get_selected_file(images, index)
    if path is None:
        return

    # The parameters are split like a command line. posix=False keeps Windows backslashes,
    # so the quotes are removed by hand afterwards.
    args_text = str(getattr(shared.opts, SETTING_OPEN_ARGS, "")).strip()
    arguments = [part.strip('"') for part in shlex.split(args_text, posix=False)]

    # The command is: program, parameters, image file
    command = [app_path] + arguments + [path]

    # Popen does not wait, so the WebUI stays usable while the program is open
    try:
        subprocess.Popen(command)
    except OSError as error:
        show_warning("The program could not be started: " + str(error))


# Deletes the file of the selected image and gives back the rest of the gallery.
def delete_selected_image(images, index):
    # No gallery change if something goes wrong
    nothing_changed = gr.update()

    # The user clicked Cancel in the question, nothing to do
    if index == CANCELLED:
        return nothing_changed

    # Never delete while an image is generated (the file could be in use)
    if shared.state.job != "":
        show_warning("Delete is not possible while an image is being generated.")
        return nothing_changed

    path = get_selected_file(images, index)
    if path is None:
        return nothing_changed

    # The gallery gave us the images as opened PIL images. An opened image keeps its file
    # locked on Windows (WinError 32), so we close all of them first. We only need the paths.
    for entry in images:
        image = entry[0] if isinstance(entry, (tuple, list)) else entry
        close = getattr(image, "close", None)
        if close is not None:
            close()

    # Files with the same name but another ending (for example "00013-xyz.txt") are deleted too.
    # Only the ones that really exist are in the list.
    base_name = os.path.splitext(path)[0]
    paths_to_delete = [path]
    for extension in EXTRA_EXTENSIONS:
        extra_path = base_name + extension
        if os.path.isfile(extra_path):
            paths_to_delete.append(extra_path)

    # Use the recycle bin if send2trash is installed, so a mistake can be undone
    try:
        from send2trash import send2trash
    except ImportError:
        send2trash = os.remove

    for file_path in paths_to_delete:
        try:
            send2trash(file_path)
        except OSError as error:
            # For example: the file is still used by another program
            show_warning("The file could not be deleted: " + str(error))
            return nothing_changed

    # The gallery without the deleted image
    remaining = []
    for position, image in enumerate(images):
        if position != index:
            remaining.append(get_path(image))
    return remaining


# Called by the WebUI after every component is created.
def on_after_component(component, **kwargs):
    elem_id = getattr(component, "elem_id", None)

    # Remember the galleries ("txt2img_gallery", "img2img_gallery")
    if elem_id in ("txt2img_gallery", "img2img_gallery"):
        GALLERIES[elem_id.replace("_gallery", "")] = component
        return

    tabname = LAST_BUTTON_OF_TAB.get(elem_id)
    if tabname is None:
        return

    # We are still inside the gr.Row of the buttons, so the new buttons are added to that row.
    # The settings are read here, while the UI is built, so a change needs "Reload UI".
    if getattr(shared.opts, SETTING_TOGGLE, True):
        toggle_button = ToolButton(
            "👁️",
            elem_id=f"{tabname}_toggle_preview",
            tooltip="Hide / show the current image.",
        )
        # No Python function is needed for hide / show, the whole work is done by the JavaScript
        toggle_button.click(
            fn=None,
            _js=TOGGLE_JS % tabname,
            inputs=[],
            outputs=[],
        )  # type: ignore

    if getattr(shared.opts, SETTING_OPEN, True):
        open_button = ToolButton(
            "↗️",
            elem_id=f"{tabname}_open_image",
            tooltip="Open the selected image file with the program from Settings > Preview Buttons.",
        )
        open_button.click(
            fn=open_selected_image,
            _js=DELETE_JS,  # same data is needed: gallery content + selected index
            inputs=[GALLERIES[tabname], open_button],  # the button is only a placeholder for the index
            outputs=[],
        )  # type: ignore

    if getattr(shared.opts, SETTING_DELETE, True):
        delete_button = ToolButton(
            "🗑️",
            elem_id=f"{tabname}_delete_image",
            tooltip="Delete the selected image file (only when no image is being generated).",
        )
        gallery = GALLERIES[tabname]
        delete_button.click(
            fn=delete_selected_image,
            _js=CONFIRM_DELETE_JS % CANCELLED,
            inputs=[gallery, delete_button],  # the button is only a placeholder for the index
            outputs=[gallery],
        )  # type: ignore


# Adds the two checkboxes to the settings page (own section "Preview Buttons").
def on_ui_settings():
    section = ("preview_buttons", "Preview Buttons")
    shared.opts.add_option(
        SETTING_TOGGLE,
        shared.OptionInfo(
            True,
            "Show the 👁️ hide / show button (needs Reload UI)",
            section=section,
        ),
    )
    shared.opts.add_option(
        SETTING_OPEN,
        shared.OptionInfo(
            True,
            "Show the ↗️ open with program button (needs Reload UI)",
            section=section,
        ),
    )
    shared.opts.add_option(
        SETTING_OPEN_APP,
        shared.OptionInfo(
            "",
            r'Program for the ↗️ button, full path, e.g. C:\Program Files\XnViewMP\xnviewmp.exe',
            section=section,
        ),
    )
    shared.opts.add_option(
        SETTING_OPEN_ARGS,
        shared.OptionInfo(
            "",
            "Parameters for the program (optional), e.g. -browse",
            section=section,
        ),
    )
    shared.opts.add_option(
        SETTING_DELETE,
        shared.OptionInfo(
            True,
            "Show the 🗑️ delete button (needs Reload UI)",
            section=section,
        ),
    )


script_callbacks.on_after_component(on_after_component)
script_callbacks.on_ui_settings(on_ui_settings)
