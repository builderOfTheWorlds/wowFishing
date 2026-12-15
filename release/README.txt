wowFishing v{version}  -  quick start
=====================================

WHAT IT DOES
Listens for the "splash" sound when a fish bites, then presses your Interact key to
reel it in and your cast key to throw the line again. It adds random pauses and breaks.
It only listens to your computer's sound output and only presses keys in the WoW window.

READ THIS FIRST
Automating gameplay is against Blizzard's Terms of Service. Your account can be
warned, suspended or banned. Randomisation lowers the risk but does not remove it.
You use this entirely at your own risk. Don't leave it running unattended for hours.


1) ONE-TIME SETUP (in World of Warcraft)
   a. Options > Sound: turn ON "Sound in Background" and make sure the game is not muted.
      The Master volume and Sound Effects volume should be on and not tiny.
   b. Options > Keybindings: bind your fishing spell/macro to the  ;  key (semicolon)
      and "Interact With Target" to the  i  key. Plain keys, no Shift/Ctrl/Alt.
      (Different keys? See "Changing settings" below.)
   c. Use windowed or windowed-fullscreen mode (not exclusive fullscreen).
   d. Start WoW normally. Do NOT run it as administrator (this program then can't reach it).

2) FIRST TIME: TEST THAT IT CAN HEAR THE FISH
   a. Unzip the whole folder somewhere (e.g. your Desktop). Don't run it from inside the zip.
   b. Double-click  1-Test-Detection.bat
      Windows may say "Windows protected your PC" because this program is not signed.
      Click "More info", then "Run anyway".
   c. In WoW, stand at the water and cast your line by hand. When a fish bites, the
      window should print:  Splash heard!
   d. Do this 3-5 times. If it hears most of them, you're ready.
      Press Ctrl+Alt+Q (or close the window) to finish.

3) FISHING
   a. Stand at the water, aim the camera at it, with WoW open.
   b. Double-click  2-Start-Fishing.bat
   c. Click into WoW, then press  Ctrl+Alt+F  to START. Press it again to STOP.
      Press  Ctrl+Alt+Q  to quit the program.
   You can use other windows while it runs; keep WoW open and not minimised.
   The program stops by itself after a few hours, if it hears no bites several times
   in a row, or if the WoW window disappears.


IF IT DOES NOT HEAR THE SPLASH
 - "I can't hear any sound":  WoW must be playing sound through your normal Windows
   output (the speakers/headset set as default in Windows sound settings). If WoW
   uses a different output, open config.local.toml in Notepad and put part of that
   device's name in  device = "..."  then run the test again.
 - Hears sound but not the splash: the test prints "Closest match to a splash".
   Below about 60% usually means the game sound is too quiet or music/effects are
   drowning it. Turn music and ambience down in WoW and raise Sound Effects.
   If the number is close to but under 85%, lower  similarity_threshold  slightly
   in config.local.toml, under a [audio] heading (e.g. 0.80).
 - It reels in too early / at the wrong times: in config.local.toml set  min_snr_db = 12
   under [audio].

CHANGING SETTINGS
Open  config.local.toml  in Notepad. Anything you write there overrides config.toml.
Do not edit config.toml itself. Example, to use different keys:

    [keys]
    cast = "4"
    interact = "e"

Save, close the program, and start it again.
There is also a [nudge] section: every 8-15 catches the character steps a tiny bit
left/right (keys q and e). If you use different strafe keys, set left_key / right_key,
or turn it off with  enabled = false.

IF SOMETHING GOES WRONG
Send logs\wowfishing.log (in this folder) to whoever gave you this program.

Uninstall: delete the folder.

LICENSE
Free software under the GNU GPL v3 (see LICENSE in this folder). No warranty.
Source code: https://github.com/builderOfTheWorlds/wowFishing
