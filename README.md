# LEGO Mario Custom Voice

**English** · [Русский](./README.ru.md)

**Give your LEGO Mario any short voice-over you like, in any language.** Record a greeting in your own voice, say a child's name, or give the figure a new way to say goodnight.

I wanted LEGO Mario to greet my son in Russian. I tried the iPhone route first, but the repackaged app wouldn't launch. On Android, the sounds were in a separate file. I changed two recordings, kept the official app installed and ran its **Restore** feature. The new voice came out of the figure's own speaker.

| Clip | Try saying | Maximum length |
| --- | --- | ---: |
| Greeting · 006 | “Hi, Alex! Let's play!” | 1.448 seconds |
| Goodnight · 007 | “Sleep tight!” | 0.856 seconds |

You supply the audio. Use a microphone or a text-to-speech voice you have permission to use. The words, language and voice are up to you. This version supports **two fixed clips**. It leaves the other sounds and the events that trigger them alone.

## Check compatibility first

| What worked in my test | Version |
| --- | --- |
| Physical figure | LEGO Mario, firmware `6.5.03.0000` |
| Phone | Samsung running the official LEGO Super Mario Android app |
| Android app | `2.11.8`, build `33261` |
| Mario asset pack | `11.5.1.226` |

The tool checks the exact original Android expansion file (OBB) by SHA-256. A different file, even one with the same name, will stop the build. Other versions, Luigi and Peach are untested.

> [!WARNING]
> This is an unofficial experiment on one figure. Restoring with modified resources can fail or leave the figure unusable. A backup lets you restore the phone file. Recovery of the figure is **not guaranteed**. Read the [rollback steps](#going-back-to-the-original-voice) before deciding whether to proceed.

## What you need

- Your own compatible installation of the official Android app and your own figure.
- A computer with Python 3.9 or later. The scripts use only the standard library.
- [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools) with `adb` on your PATH, a USB data cable, about 3 GB free on the computer and at least 1.3 GB free on the phone.
- One or two short WAV files. No game files, recordings or firmware are included here.

Download this repository using **Code → Download ZIP**, extract it and open a terminal in the extracted folder. Use `python` or `py -3` instead of `python3` if needed. Run all commands from that folder.

## 1. Back up the original

Keep the figure off during phone setup. Launch the official app once to let it finish downloading its data, then close it. Connect just one Android phone by USB. Enable [USB debugging](https://developer.android.com/tools/adb#Enabling) and authorize only your own computer.

```sh
adb devices
python3 phone.py backup
```

The first command should show one USB device marked `device`. The second copies the original OBB into `private/original/` and checks its hash. If access is denied or the version differs, stop here. No root access is needed on the tested setup.

## 2. Make it yours

Record a line, trim the pauses, then export it as **mono PCM WAV, 16,000 Hz, 8-bit unsigned or 16-bit signed**. Shorter clips are padded with silence. Longer ones are rejected so the last word won't get cut off.

Save your recordings as `private/hello.wav` and `private/night.wav`. If you only want one new line, omit the other option.

```sh
python3 voice.py --greeting private/hello.wav --goodnight private/night.wav
python3 voice.py --verify
```

This builds and checks a separate file in `private/custom/`. Neither command touches your phone. Listen to your WAVs before proceeding. Keep **both OBB files** until you have finished with this voice, including any rollback.

## 3. Put the verified copy on the phone

Save your game. The first command below is a dry run. The second closes the app and replaces its resource file after checking the temporary copy on the phone.

```sh
python3 phone.py install
python3 phone.py install --apply
```

Open LEGO Super Mario manually, wait for the main menu and run the following check.

```sh
python3 phone.py status
```

Only continue if the app is working and you see **Verified custom OBB on phone.** If you see an error, an update prompt or an unexpected file, stop before touching the figure. This check confirms which file is on the phone. It cannot tell you what the figure will accept.

## 4. Transfer the voice to the figure

Use fresh batteries and keep the phone charged. Turn on Mario, connect through the Android app and choose **Settings → Restore your LEGO Mario**. Follow the in-app prompts. Keep the app open and Mario nearby until the process finishes. [LEGO's restore instructions](https://www.lego.com/en-us/service/help-topics/article/lego-super-mario-troubleshooting) allow 20–30 minutes.

Once the app says it has finished, try the greeting and goodnight sounds. A normal Bluetooth connection alone did not perform the full transfer in my tests. Turn off USB debugging when you are done.

## Going back to the original voice

Keep the same `private/original/` and `private/custom/` pair. With the figure disconnected and no restore in progress, run these commands.

```sh
python3 phone.py restore
python3 phone.py restore --apply
python3 phone.py status
```

Wait for **Original OBB.** This puts the original resources back on the phone. To put them back on the figure, reopen the official app and complete its Restore procedure again. If the phone file is unrecognized or the figure won't connect, stop and consult [LEGO support](https://www.lego.com/service).

For another voice, return the phone to the original first, then move the previous `private/custom/` folder somewhere safe. The builder refuses to overwrite existing files.

## How it works

[voice.py](voice.py) changes unsigned 8-bit PCM samples inside a stored ZIP entry and updates the entry's two CRC-32 fields. It verifies that **every other byte** of the OBB stayed identical. The APK and firmware code are untouched. [phone.py](phone.py) only handles the Android file. The official app handles Bluetooth.

The builder reproduced the exact OBB that worked on my figure, byte for byte. The portable USB helper was tested with a simulated device. The original hands-on test used a Mac-specific helper. Run `python3 -m unittest -v` to run the offline tests without LEGO files or a phone.

If you report a result, please include the figure model, app build, firmware version and the step that worked or failed. Keep recordings, personal names, device IDs, Bluetooth logs and game files private.

Independent fan project. LEGO and Super Mario are trademarks of their respective owners. This project is unaffiliated with LEGO or Nintendo.
