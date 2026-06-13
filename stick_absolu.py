"""
Stick Absolu — Joystick droit en souris absolue + full clavier/souris.
Le jeu voit uniquement un clavier et une souris. Aucune manette.

Nécessite Windows 10/11 + Python 3.10+. Zéro dépendance externe.
Licence MIT.

Démo : https://github.com/Sprize1/absolute-stick
"""

import ctypes
from ctypes import wintypes
import time, math, threading, sys, traceback

# ============================================================
# CONFIG
# ============================================================
DEADZONE = 0.08
CURVE = 2.2
YAW_MAX = 180.0
PITCH_MAX = 90.0
CPD = 18.0
POLL_RATE = 500
WASD_DEADZONE = 0.15

# ============================================================
# XInput
# ============================================================
class XGAMEPAD(ctypes.Structure):
    _fields_ = [
        ("wButtons", wintypes.WORD), ("bLeftTrigger", wintypes.BYTE),
        ("bRightTrigger", wintypes.BYTE), ("sThumbLX", wintypes.SHORT),
        ("sThumbLY", wintypes.SHORT), ("sThumbRX", wintypes.SHORT),
        ("sThumbRY", wintypes.SHORT),
    ]
class XSTATE(ctypes.Structure):
    _fields_ = [("dwPacketNumber", wintypes.DWORD), ("Gamepad", XGAMEPAD)]

for dll in ("xinput1_4", "xinput9_1_0"):
    try:
        _xi = getattr(ctypes.windll, dll)
        break
    except: continue
else:
    print("[ERREUR] XInput introuvable."); sys.exit(1)

_XInputGetState = _xi.XInputGetState
_XInputGetState.argtypes = [wintypes.DWORD, ctypes.POINTER(XSTATE)]
_XInputGetState.restype = wintypes.DWORD

# ============================================================
# SendInput
# ============================================================
user32 = ctypes.windll.user32
PUL = ctypes.POINTER(ctypes.c_ulong)

class MI(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", PUL)]
class KI(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", PUL)]
class IU(ctypes.Union):
    _fields_ = [("mi", MI), ("ki", KI)]
class INP(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", IU)]

MOVE = 0x0001; KEYUP = 0x0002; SCANCODE = 0x0008
LDOWN = 0x0002; LUP = 0x0004; RDOWN = 0x0008; RUP = 0x0010

def send_mouse(dx, dy):
    if dx == 0 and dy == 0: return
    i = INP(); i.type = 0; i.union.mi.dx = dx; i.union.mi.dy = dy
    i.union.mi.dwFlags = MOVE
    user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(i))

def send_key(vk, down):
    i = INP(); i.type = 1
    i.union.ki.wVk = vk
    sc = SC.get(vk, 0)
    i.union.ki.wScan = sc
    i.union.ki.dwFlags = SCANCODE if down else (SCANCODE | KEYUP)
    user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(i))

def send_mbtn(flags):
    i = INP(); i.type = 0; i.union.mi.dwFlags = flags
    user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(i))

# ============================================================
# VK codes
# ============================================================
VK_W = 0x57; VK_A = 0x41; VK_S = 0x53; VK_D = 0x44
VK_SPACE = 0x20; VK_CTRL = 0x11; VK_SHIFT = 0x10
VK_R = 0x52; VK_E = 0x45; VK_Q = 0x51; VK_F = 0x46
VK_1 = 0x31; VK_2 = 0x32; VK_3 = 0x33; VK_4 = 0x34
VK_TAB = 0x09; VK_ESC = 0x1B; VK_ALT = 0x12

# Scan codes pour touches (Set 1)
SC = {
    VK_W: 0x11, VK_A: 0x1E, VK_S: 0x1F, VK_D: 0x20,
    VK_SPACE: 0x39, VK_CTRL: 0x1D, VK_SHIFT: 0x2A,
    VK_R: 0x13, VK_E: 0x12, VK_Q: 0x10, VK_F: 0x21,
    VK_1: 0x02, VK_2: 0x03, VK_3: 0x04, VK_4: 0x05,
    VK_TAB: 0x0F, VK_ESC: 0x01, VK_ALT: 0x38,
}

# Mapping boutons XInput → VK
BTN_MAP = {
    0x1000: VK_SPACE,  # A → Jump
    0x2000: VK_CTRL,   # B → Crouch
    0x4000: VK_R,      # X → Reload
    0x8000: VK_E,      # Y → Interact
    0x0100: VK_Q,      # LB
    0x0200: VK_F,      # RB
    0x0040: VK_SHIFT,  # L3
    0x0080: VK_ALT,    # R3
    0x0010: VK_ESC,    # Start
    0x0020: VK_TAB,    # Back
    0x0001: VK_1,      # DPad U
    0x0002: VK_2,      # DPad D
    0x0004: VK_3,      # DPad L
    0x0008: VK_4,      # DPad R
}

# ============================================================
# Pipeline
# ============================================================
def radial_deadzone(rx, ry, th):
    m = math.sqrt(rx*rx + ry*ry)
    if m < th: return 0.0, 0.0
    nm = (m - th) / (1.0 - th)
    s = nm / m
    return rx*s, ry*s

def apply_curve(rx, ry, p):
    m = math.sqrt(rx*rx + ry*ry)
    if m < 0.0001: return 0.0, 0.0
    nm = m ** p; s = nm / m
    return rx*s, ry*s

# ============================================================
# État global
# ============================================================
active = True; running = True; debug = False
prev_yaw = 0.0; prev_pitch = 0.0
keys_down = set()   # VK codes actuellement enfoncés
lt_down = False; rt_down = False

def release_all():
    global lt_down, rt_down
    for vk in list(keys_down):
        send_key(vk, False)
    keys_down.clear()
    if lt_down:
        send_mbtn(RUP); lt_down = False
    if rt_down:
        send_mbtn(LUP); rt_down = False

def hotkey_loop():
    global active, running, debug, prev_yaw, prev_pitch, CPD
    was = {}
    while running:
        for k, vk in [("f5", 0x74), ("f6", 0x75), ("f7", 0x76), ("f8", 0x77), ("f9", 0x78)]:
            p = user32.GetAsyncKeyState(vk) & 0x8000
            if p and not was.get(k, False):
                if k == "f5":
                    debug = not debug
                    print(f"\n[DEBUG {'ON' if debug else 'OFF'}] CPD={CPD}")
                elif k == "f6":
                    CPD += 1.0; print(f" CPD={CPD}")
                elif k == "f7":
                    CPD = max(1.0, CPD - 1.0); print(f" CPD={CPD}")
                elif k == "f8":
                    active = not active
                    if not active: release_all()
                    print(f"\n[{'ON' if active else 'OFF'}]")
                elif k == "f9":
                    prev_yaw = prev_pitch = 0.0
                    print("\n[RESET]")
            was[k] = p
        time.sleep(0.05)

# ============================================================
# Main
# ============================================================
def main():
    global active, running, prev_yaw, prev_pitch, lt_down, rt_down

    # Trouve la manette (scan tous les slots XInput)
    joy_index = -1
    for idx in range(4):
        s = XSTATE()
        if _XInputGetState(idx, ctypes.byref(s)) == 0:
            joy_index = idx
            break

    if joy_index < 0:
        print("[ERREUR] Aucune manette XInput detectee.")
        print("  Verifie HidHide : C:\\Python314\\python.exe doit etre whiteliste")
        print("  Ou desactive HidHide")
        sys.exit(1)

    print("=" * 50)
    print("  STICK ABSOLU v5 — full clavier/souris")
    print(f"  Manette : slot XInput {joy_index}")
    print(f"  YAW={YAW_MAX}  PITCH={PITCH_MAX}  CPD={CPD}")
    print("  F5=debug  F6=CPD+  F7=CPD-  F8=ON/OFF  F9=reset")
    print("=" * 50)

    threading.Thread(target=hotkey_loop, daemon=True).start()

    state = XSTATE()
    dt = 1.0 / POLL_RATE
    tick = 0

    try:
        while running:
            ok = _XInputGetState(joy_index, ctypes.byref(state)) == 0

            if ok and active:
                pad = state.Gamepad

                # === Stick droit → souris ===
                rx =  pad.sThumbRX / 32767.0
                ry = -pad.sThumbRY / 32767.0
                rx, ry = radial_deadzone(rx, ry, DEADZONE)
                rx, ry = apply_curve(rx, ry, CURVE)

                dyaw = rx * YAW_MAX
                dpitch = ry * PITCH_MAX
                dd_yaw = dyaw - prev_yaw
                dd_pitch = dpitch - prev_pitch
                cx = int(dd_yaw * CPD)
                cy = int(dd_pitch * CPD)
                if cx != 0 or cy != 0:
                    send_mouse(cx, cy)
                prev_yaw, prev_pitch = dyaw, dpitch

                # === Stick gauche → WASD ===
                lx = pad.sThumbLX / 32767.0
                ly = pad.sThumbLY / 32767.0  # stick haut = W = positif
                for vk, want in [
                    (VK_W, ly > WASD_DEADZONE),
                    (VK_S, ly < -WASD_DEADZONE),
                    (VK_A, lx < -WASD_DEADZONE),
                    (VK_D, lx > WASD_DEADZONE),
                ]:
                    if want and vk not in keys_down:
                        send_key(vk, True)
                        keys_down.add(vk)
                    elif not want and vk in keys_down:
                        send_key(vk, False)
                        keys_down.discard(vk)

                # === Boutons → touches ===
                btns = pad.wButtons
                for mask, vk in BTN_MAP.items():
                    pressed = bool(btns & mask)
                    if pressed and vk not in keys_down:
                        send_key(vk, True)
                        keys_down.add(vk)
                    elif not pressed and vk in keys_down:
                        send_key(vk, False)
                        keys_down.discard(vk)

                # === Gâchettes → clics souris ===
                # LT = clic droit (viser)
                if pad.bLeftTrigger > 128:
                    if not lt_down:
                        send_mbtn(RDOWN); lt_down = True
                else:
                    if lt_down:
                        send_mbtn(RUP); lt_down = False
                # RT = clic gauche (tirer)
                if pad.bRightTrigger > 128:
                    if not rt_down:
                        send_mbtn(LDOWN); rt_down = True
                else:
                    if rt_down:
                        send_mbtn(LUP); rt_down = False

                # === Debug ===
                if debug:
                    tick += 1
                    if tick % 50 == 0:
                        print(f"  stick=({rx:+.2f},{ry:+.2f})  "
                              f"yaw={dyaw:+.0f}°  keys={len(keys_down)}  "
                              f"LT={lt_down} RT={rt_down}")

            else:
                if prev_yaw != 0.0 or prev_pitch != 0.0:
                    prev_yaw = prev_pitch = 0.0

            time.sleep(dt)

    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"\n[ERREUR] {e}")
        traceback.print_exc()
    finally:
        running = False
        release_all()
        print("\nTerminé.")

if __name__ == "__main__":
    main()
