# Film menu for the Kodak EasyShare M530

*[Version française](README.md)*

This project adds film looks to the **Color mode** setting of the Kodak EasyShare M530. Everything loads from the SD card at each power-on. **Nothing is installed in the camera**: turn it off, remove the `Batch` folder, and it is back to stock.

![Simulation of the 5 films](exemples/simulation-colorado.jpg)

*Computer simulation on a public-domain photo, not a photo taken with the M530.*

- Ready to use: Gold 200, Portra 400, Kodachrome 64, Vision3 500T, Fuji C200.
- To compute yourself: PROVIA, Velvia, ASTIA, CLASSIC CHROME, REALA ACE, ACROS.

## Read this first

- **Firmware 1.60 only.** Memory addresses differ between versions and models. The scripts check several values before writing and stop on a mismatch, but do not rely on that: do not try another version.
- A script can freeze the camera. If so, remove the battery and the card, delete `Batch` on a computer, and power on again.
- Use at your own risk. No warranty.

**Test status:** the 5-film and 11-film versions both work on one M530 running firmware 1.60, the only camera tested. The looks were compared with the simulations at ISO 80, using the 11-film version. ISO 800 and above is untested.

To check the firmware version, create an empty `HiddenMenu` folder on the card, go to Menu > Setup > About, hold **Delete** and press **right**, then open `FIRMWARE VERSION`: `MAIN` must read **1.6000**. **Do not open `NAND TOOL`**: it contains commands that erase the firmware.

## Install

1. Turn the camera off and put the SD card in a computer.
2. Copy [`carte-sd/Batch`](carte-sd/Batch) to the root of the card, next to `DCIM`.
3. Put the card back and power on, USB unplugged.
4. Wait one minute without touching the buttons.
5. In **P** mode, open Menu > **Color mode** and pick a film.

The screen keeps its normal colors; only the saved photo gets the look. The choice is lost at power-off, and `Batch` must stay on the card. There is no grain or halation.

**Uninstall:** turn the camera off and delete `Batch` from the card.

## Add the 6 Fujifilm modes

I found no text allowing redistribution of Fujifilm's LUTs, so neither the LUTs nor the resulting settings are included. To compute them for your personal use, install Python 3.10 or later, download the **GFX ETERNA 55** pack from [Fujifilm's LUT page](https://www.fujifilm-x.com/en-us/support/download/lut/), then run:

```
pip install -r requirements.txt
python ajouter_fujifilm.py path/to/gfx-eterna-55-3d-lut-v110.zip
```

Replace `Batch` on the card with `Batch-11-films/Batch`. Do not publish that folder.

## Licences

- Code: [GPL-3.0-or-later](LICENSE).
- Settings of the 5 films, including those inside `carte-sd/Batch`, and simulated images: [CC BY-SA 4.0](LICENSES/SPEKTRAFILM_LICENSE.txt), derived from [spektrafilm](https://github.com/andreavolpato/spektrafilm) by Andrea Volpato.
- Full credits: [CREDITS.md](CREDITS.md).

Independent project, not affiliated with Kodak or Fujifilm. Film and brand names belong to their owners and only describe the intended looks. Technical notes (in French): [docs/firmware.md](docs/firmware.md).
