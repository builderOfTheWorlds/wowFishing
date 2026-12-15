# Release plan: friend-friendly wowFishing build

Audience: a friend with little technical knowledge, similar WoW setup, aware of ToS risk.
Distribution: Gitea (private, LAN) -> public GitHub repo -> GitHub Releases page (zip).

## Decisions
- Ship a PyInstaller onedir build in a zip: no Python install needed.
- Two double-click launchers in the zip: `1-Test-Detection.bat` (listen only, no keys) and `2-Start-Fishing.bat`.
- Console shows plain-English lines only; the detailed key=value log goes to `logs/wowfishing.log`. `--verbose` restores raw console logs.
- `--test-mode`: runs audio capture + detector, never sends keys; prints "Splash heard!", periodic status (sound level, closest match), and a summary on quit.
- Release config = repo `config.toml` deep-merged with `release/config.overrides.toml` (generic audio device, conservative session limits). `config.local.toml` never ships.
- Friend-facing `release/README.txt` (one page, plain words).

## Steps
1. [x] Commit pending work (99e18c0).
2. [ ] src/console.py + logging_setup friendly handler, src/listen_test.py, src/preflight.py, src/version.py, main.py wiring, frozen-aware paths.
3. [ ] tests for the new modules.
4. [ ] release/ assets + tools/build_release.py (PyInstaller, zip, sha256).
5. [ ] Build, smoke-test the exe (dry-run + test-mode), verify zip contents.
6. [ ] Public-repo hygiene (CLAUDE.md / .claude / internal IPs), README + docs update.
7. [ ] Push to GitHub, create release v0.1.0, attach zip. Needs GitHub auth from the user.

## Open risks
- Detection tuned on one PC; friend may need threshold tweaks (test mode shows the numbers).
- Unsigned exe: SmartScreen warning, possible antivirus false positive.
- WoW run as administrator blocks background key posting.
