"""Startup checklist: tell the user, in plain words, what the program is set up to do."""


def preflight_lines(cfg: dict, wow_found: bool, test_mode: bool, version: str) -> list[str]:
    """Return the lines to show at startup. Pure function so it is easy to test."""
    keys, window = cfg["keys"], cfg["window"]
    lines = [f"wowFishing v{version}" + (" - TEST MODE (no keys will be pressed)" if test_mode else "")]
    if wow_found:
        lines.append("[ok] World of Warcraft window found.")
    else:
        lines.append("[!!] World of Warcraft window NOT found. Start the game (windowed or windowed-fullscreen) "
                     "and log in to your character.")
    if not test_mode:
        lines.append(f"[..] Keys sent to WoW: cast = '{keys['cast']}', interact = '{keys['interact']}'. "
                     "These must match your WoW keybinds.")
        if window.get("mode") == "background":
            lines.append("[..] You can use other windows while this runs, but keep WoW open (not minimized).")
    return lines


def controls_lines(cfg: dict, test_mode: bool) -> list[str]:
    keys = cfg["keys"]
    quit_key = keys["quit_hotkey"].upper()
    if test_mode:
        return [f"Cast your line by hand in WoW and wait for a bite. Press {quit_key} to finish."]
    return [f"Press {keys['toggle_hotkey'].upper()} to START or STOP fishing. Press {quit_key} to quit.",
            "Stand at the water first and aim the camera at it."]
