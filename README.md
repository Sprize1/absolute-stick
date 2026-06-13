# Absolute Stick

Maps a controller's right stick to absolute mouse position — stick angle = camera angle. The game sees only keyboard + mouse input. No virtual devices, no drivers, no ban risk.

Requires Windows 10/11 + Python 3.10+. Zero dependencies.

## How it works

Stick position is converted to a desired yaw/pitch angle. The difference from the previous frame is sent as a relative mouse delta via SendInput. Releasing the stick sends the exact inverse delta, so the camera always returns to center. Holding the stick still sends nothing — the camera stays put.

## Quick start

```bash
git clone https://github.com/Sprize1/absolute-stick.git
cd stick-absolu
python stick_absolu.py
```

- **F6** — Increase sensitivity (CPD +1)
- **F7** — Decrease sensitivity (CPD −1)
- **F8** — Toggle ON/OFF
- **F9** — Reset camera angles
- **F5** — Print debug values to console

### Calibrating

Push the stick to the edge. If the camera doesn't turn far enough, spam F6. If it spins too fast, spam F7. Aim for stick full-right ≈ 180° turn. The value is stored in the script (`CPD` variable).

## Default mapping

Edit `BTN_MAP` in `stick_absolu.py` to change keys.

Right stick → Mouse (absolute)
Left stick → WASD
A → Space
B → Ctrl
X → R
Y → E
LB → Q
RB → F
LT → Right click (aim)
RT → Left click (shoot)
DPad → 1-4
Start → Escape
Back → Tab

## Config

All in the `CONFIG` section at the top of the script.

- **CPD** (18.0) — Counts Per Degree, sensitivity
- **DEADZONE** (0.08) — Radial deadzone
- **CURVE** (2.2) — Response curve, >1 adds precision near center
- **YAW_MAX** (180.0) — Max horizontal angle, 360° total range
- **PITCH_MAX** (90.0) — Max vertical angle

## License

MIT
