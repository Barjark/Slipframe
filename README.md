# Slipframe

**Slipframe is a live datamoshing camera for Windows.** It takes a webcam, a local video, or the built-in animation and lets movement drag pieces of earlier frames across the picture. You can preview the result locally or send it to Discord, a browser, or another app through the OBS virtual camera driver.

Turn your head with **Mosh** active and your face leaves a trail. Press **Stop mosh**, then pass a hand across your face. The trail moves with your fingers and breaks up as fresh detail returns. Press **Clear trails** when you want a clean picture immediately.

![Slipframe running Classic mosh on the built-in animated sunset, with effect controls and global shortcuts visible](docs/slipframe.png)

[Run from source](#run-from-source) · [Connect a camera](#connect-a-camera) · [Controls](#controls) · [How it works](#how-it-works) · [Build a Windows app](#build-a-windows-app)

## Run from source

This repository contains the Python source, demo artwork, tests, and Windows build scripts. If you already have the packaged app, open `Slipframe.exe` and skip to [Connect a camera](#connect-a-camera). Keep the adjacent `_internal` folder with the executable.

Use **64-bit Windows**, **64-bit Python 3.11**, and PowerShell. Clone the repository with a GitHub account that has access. You can also download the source ZIP from GitHub and open PowerShell in the extracted folder.

```powershell
git clone https://github.com/Barjark/Slipframe.git
cd Slipframe
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe slipframe.py
```

Slipframe opens on **Demo signal** with virtual output off. Try the animation first. You can use the preview without a webcam or OBS installed. To use a local video, drop it onto the window or choose **Demo signal → Open video**. Videos loop silently.

## Connect a camera

1. Open the **Demo signal** menu above the preview and pick your webcam. Use the circular arrow next to the menu to rescan after connecting a device.
2. Open **Settings** and start with **1280 × 720 at 30 FPS**. Choose the **Classic mosh** preset to try the hand movement described above.
3. For use in another app, install [OBS Studio](https://obsproject.com/) with its virtual camera driver. Leave OBS's own virtual camera output stopped. Slipframe sends frames to the driver directly.
4. Click **Start virtual camera** in Slipframe. In Discord's **Voice & Video** settings or the browser's camera selector, choose the device named at the bottom right of Slipframe. It may have a custom name.
5. Keep Slipframe running. You can minimize it and use the global shortcuts while another app has focus.

The receiving app gets the processed video without the controls, badges, or clock. Choose your microphone separately. **Stop virtual camera** ends virtual output. To release the webcam too, switch back to Demo signal or close Slipframe.

## Controls

| Default shortcut | Action |
| --- | --- |
| **F8** | Start moshing, switch to recovery, or start again from the recovering image. |
| **F9** | Freeze the preview and outgoing frame. Press again to resume. |
| **F10** | Clear all trails and unfreeze. If Mosh is active, it starts again from the fresh frame. |
| **Ctrl + F8** | Cycle through built-in and saved presets. |
| **Ctrl + Shift + F8** | Start or stop the virtual camera independently of the effect. |

Open **Shortcuts** to change or disable a binding. Windows may reserve a key or another app may already use it. Double-click the preview for full screen and press **Esc** to return. The mirror button flips both the preview and the outgoing video.

### Choose a look

| Mode | What happens when you move | Built-in presets |
| --- | --- | --- |
| Mosh | Blocks of the previous image follow the direction of movement. | Classic mosh, Broken signal, Slow dissolve |
| Bloom | Blocks repeat earlier motion, stretching edges into trails. | Vector bloom, Color bleed |
| Melt | Moving regions fall vertically at different speeds. | Pixel rain |

For chunky trails, start with **Broken signal**. For a face that comes back in pieces, start with **Classic mosh**, move briefly, press **F8** to enter **Recovery**, then sweep your hand down your face. A second pass can restore more detail.

| Setting | Range | What it changes |
| --- | --- | --- |
| Motion gain | 0–400% | How far the effect moves each block. At 100%, the displacement follows the measured motion. |
| Block size | 4–64 px | The size of regions that share a motion vector. Try 24–32 px for visible block edges. |
| Persistence | 0–100% | How long previous frames survive. At 100%, old pixels can persist until you clear them. |
| Sensitivity | 0–100% | How easily small movements trigger the active effect. Lower it if webcam noise makes still areas drift. |
| Color split | 0–32 px | How far the red and blue channels shift in opposite directions. |
| Effect mix | 0–100% | How much of the processed image appears over the clean input. |

Click a number to type a value. Double-click a slider to restore that preset's value. The bookmark saves a custom preset. The circular arrow in **Effect controls** restores all values for the selected preset.

## How it works

Datamoshing takes advantage of how compressed video describes movement between frames. If a decoder starts with the wrong picture, instructions intended to move a face or a hand can move pieces of a different image instead. Slipframe uses two stages to give you control over that effect.

1. **Active mosh.** OpenCV estimates motion between consecutive clean frames using DIS optical flow. Slipframe groups those vectors into blocks and uses them to sample the previous processed image. Repeating this step builds trails. Persistence controls how much fresh detail enters the feedback loop.
2. **Recovery.** A local H.264 encoder predicts new frames from the clean camera image. The decoder starts with the last distorted image and skips the clean replacement keyframe. The following predicted frames carry old pixels along with real motion and add new detail. Movement also reduces lingering color drift. When the result closely matches the live feed, Slipframe returns to direct video.

The camera reader, processing loop, and interface run separately. The preview and virtual camera use the same processed frame. The camera reader keeps the latest frame so slower processing does not build up a queue of old images.

### Local data and privacy

Slipframe processes video on the computer. It does not record footage, capture microphone audio, or upload video. When virtual output is enabled, apps that open the virtual camera can receive the frames. A calling app can then transmit them to other people.

Settings, custom presets, and shortcut assignments are saved in `settings.json` in the user's Slipframe configuration folder. The app registers the selected shortcuts with Windows while it runs.

## Build a Windows app

After installing the dependencies above, close any running copy of the packaged app and run these commands from the repository root.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\build.ps1
```

The build produces `Slipframe\Slipframe.exe` and a local `Launch Slipframe.lnk` shortcut. PyInstaller rebuilds the output folder, so keep personal files outside it. To move the app, copy the entire generated `Slipframe` folder. Python is only needed for development and building. A receiving computer still needs the virtual camera driver for output.

### Tests and diagnostics

The unit tests use generated frames. They check that old pixels move with the scene, an object passing across the picture can restore the background, and the effect can resume or reset. They also cover the supported canvas sizes, shortcut handling, and demo animation.

An optional loopback test sends generated color bars through the OBS virtual camera and reads them back through DirectShow. Close Slipframe and disconnect camera clients first, since the test pattern is visible to any active receiver.

```powershell
.\.venv\Scripts\python.exe verify_output.py
```

### Troubleshooting

| Symptom | What to try |
| --- | --- |
| Webcam missing or busy | Check Windows camera access for desktop apps, close other camera users, reconnect the device, and rescan. |
| Virtual camera unavailable | Stop any other virtual camera sender. Check the OBS driver installation and restart the receiving app. |
| Preview works but the call shows clean video | Select the virtual output name shown in Slipframe instead of the physical webcam. |
| Old frame after a format change | Turn video off and back on in the receiving app. Changing resolution or frame rate restarts the input. |
| Slow processing | Try 960 × 540 at 30 FPS. Available canvas sizes run from 640 × 360 to 1920 × 1080 with targets of 24, 30, or 60 FPS. Actual performance depends on the camera and computer. |
| Trails are still visible after Stop mosh | Recovery depends on movement. Press **F10** to clear the picture immediately. |

The status bar reports the output loop rate and average processing and send time. The millisecond figure excludes camera capture and delays in the calling app.

### Source guide

| File | Responsibility |
| --- | --- |
| `slipframe.py`, `design.py` | PySide6 interface, preview, settings, and presets |
| `engine.py` | Optical flow, block feedback, H.264 recovery, and demo animation |
| `pipeline.py` | Camera discovery, capture, file playback, frame timing, and virtual output |
| `shortcuts.py` | Windows global shortcuts and the binding editor |
| `make_signal.py`, `assets/` | Generator and artwork for the animated demo |
| `test_engine.py`, `verify_output.py` | Unit tests and the optional virtual camera loopback test |
| `build.ps1`, `package-notices.ps1` | Windows packaging, bundled documentation, and dependency notices |
