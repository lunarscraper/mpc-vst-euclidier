#!/usr/bin/env python3
"""Generate Euclidier's skin inputs: params.json, layout.conf and images/ (needs Pillow).

The step displays (8 lane rows, one circle) must resize with the lane's step count, but a skin is a fixed set of
components. So each display is built from "size classes": for every class capacity `cap` there are `cap` cell
parameters (hidden / off / on) and one ring parameter (the playhead position). The plugin (euclidier_vst.cpp)
polls each lane's `l<N>_pattern` from the engine and shows only the class that fits the lane's step count.

  g<lane>_<cap>_<slot>   lane row cell      (lane 1..8)         options: hidden, off, on, off+playhead, on+playhead
  c<cap>_<slot>          circle cell        (selected lane)     same options
The playhead is a cell state, not an overlay: MPC crops each picture to an opaque rectangle, so a ring image
laid over the cells hid them.

euclidier_vst.cpp parses these key names at startup, so keep the names in step with it.

lunarscraper fork additions (on top of upstream's design):
  cc_ch                  "Control Ch" (OFF, 1..16): the channel the plugin's "Control In" port listens on for CC control.
                         Wrapper-only (the engine doesn't know the key), appended LAST so every upstream key keeps its index.
  preset_load/_save      marked momentary, so the SETUP page's LOAD/SAVE buttons spring back.
  tab SETUP              engine preset bank (PRESET, LOAD, SAVE) and CONTROL CH.
  Q-Links                knobs only (no switches): ALL = the eight lanes' FILL (shown as a readout per row), SETUP = PRESET and CONTROL CH.
  to_clip, clip_bars,    TO CLIP (1.4.0): writes the lanes into the clip selected on the Force (mpc-clip-bridge); CLIP LEN,
  clip_lanes, clip_status  CLIP LANES (ALLE in one clip, VERTEILT one track per lane, or one lane), CLIP (result). Wrapper-only,
                         appended after cc_ch (params.lock keeps the order).
  Force-Look (1.4.0)     violet, after mpc-vst-rattler 1.1: layout.theme carries style=plain and the #@look colours; the pages
                         get #@title / #@frame / #@text lines that force_look.py (skin_post) draws.
Run:  docker run --rm -u $(id -u):$(id -g) -v $PWD:/w -w /w mpc-vst-html-art python3 make_skin.py
"""
import json
import math
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "images")
os.makedirs(IMG, exist_ok=True)

CELL_OPTS = ["-", "OFF", "ON", "OFF >", "ON >"]
CELL_FILES = ["off", "on", "cur_off", "cur_on"]


def grid_opts(cap):
    return CELL_OPTS if cap <= GRID_CUR_MAX else CELL_OPTS[:3]
MAX_STEPS = 32   # the whole design is capped at 32 steps (the engine allows 64): fewer components, faster page changes
GRID_CAPS = [8, 16, 32]
CIRCLE_CAPS = [8, 12, 16, 24, 32]
GRID_CUR_MAX = 16   # lane-row classes up to this size show the play-head (a cell state); the 32-step row doesn't

# colours (match layout.conf's theme)
OFF, ON, CUR = (24, 12, 42), (226, 204, 255), (255, 255, 255)   # Force-Look violet (1.4.0)
OUTLINE = (98, 64, 150)

# lane rows (layout coords: skin y + 86)
ROW0, ROW_PITCH, CELL_H = 212, 62, 44
GX0, GW = 175, 820
# circle
CCX, CCY, CR = 331, 452, 148
CIRC_BOX = 344


def save(img, name):
    img.save(os.path.join(IMG, name))


def cell_img(w, h, color):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], fill=color + (255,), outline=OUTLINE + (255,))
    return im


def grid_geometry(cap):
    pitch = GW / cap
    cw = max(4, int(round(pitch)) - 3)
    return pitch, cw


def circle_dot_r(cap):
    return int(max(4, min(15, CR * math.sin(math.pi / cap) * 0.72)))


def circle_pos(cap, slot):
    a = -math.pi / 2 + 2 * math.pi * slot / cap
    return CCX + CR * math.cos(a), CCY + CR * math.sin(a)


def cur_cell_img(w, h, color):
    im = cell_img(w, h, color)
    ImageDraw.Draw(im).rectangle([0, 0, w - 1, h - 1], outline=CUR + (255,), width=4)
    return im


def make_images():
    for cap in GRID_CAPS:
        pitch, cw = grid_geometry(cap)
        save(cell_img(cw, CELL_H, OFF), "cell_%d_off.png" % cap)
        save(cell_img(cw, CELL_H, ON), "cell_%d_on.png" % cap)
        if cap <= GRID_CUR_MAX:
            save(cur_cell_img(cw, CELL_H, OFF), "cell_%d_cur_off.png" % cap)
            save(cur_cell_img(cw, CELL_H, ON), "cell_%d_cur_on.png" % cap)
    for cap in CIRCLE_CAPS:
        r = circle_dot_r(cap)
        for name, col in (("off", OFF), ("on", ON)):
            for cur in (False, True):
                im = Image.new("RGBA", (2 * r + 2, 2 * r + 2), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                d.ellipse([0, 0, 2 * r, 2 * r], fill=col + (255,), outline=(CUR if cur else OUTLINE) + (255,), width=3 if cur else 1)
                save(im, "dot_%d_%s%s.png" % (cap, "cur_" if cur else "", name))
    for size in (44,):   # on/off toggles: lime lamp / dark lamp
        for name, face, ring in (("off", (46, 22, 80), (106, 63, 176)), ("on", (199, 155, 255), (236, 222, 255))):
            big = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
            d = ImageDraw.Draw(big)
            d.ellipse([4, 4, size * 4 - 5, size * 4 - 5], fill=ring + (255,))
            inset = size * 4 // 9
            d.ellipse([inset, inset, size * 4 - inset - 1, size * 4 - inset - 1], fill=face + (255,))
            save(big.resize((size, size), Image.LANCZOS), "lamp%d_%s.png" % (size, name))
    im = Image.new("RGBA", (CIRC_BOX, CIRC_BOX), (0, 0, 0, 0))   # guide circle
    c = CIRC_BOX // 2
    ImageDraw.Draw(im).ellipse([c - CR, c - CR, c + CR, c + CR], outline=(106, 63, 176, 255), width=2)
    save(im, "circle_guide.png")


def make_params():
    base = json.load(open(os.path.join(HERE, "module.json")))["chain_params"]
    params = [dict(p) for p in base]
    for p in params:   # the row label under each lane toggle is the parameter's name
        if p["key"].endswith("_enable") and p["key"][1:2].isdigit():
            p["name"] = "Lane " + p["key"][1]
        if p["key"].endswith("_ch"):
            p["name"] = "MID CH."
        if p["key"].rsplit("_", 1)[-1] in ("steps", "fill", "shift", "loop") and "max" in p:
            p["max"] = min(p["max"], MAX_STEPS)
    lane = {p["key"][3:]: p for p in base if p["key"].startswith("l1_")}
    params.append({"key": "sel", "name": "Lane", "options": ["LANE %d" % i for i in range(1, 9)]})
    for k, p in lane.items():   # the selected lane's own copy of every lane parameter
        q = dict(p)
        if k == "ch":
            q["name"] = "MID CH."
        if k in ("steps", "fill", "shift", "loop"):
            q["max"] = min(q["max"], MAX_STEPS)
        q["key"] = "sel_" + k
        params.append(q)
    params.append({"key": "rand_all", "name": "Randomise All", "momentary": True})
    params.append({"key": "rand_sel", "name": "Randomise Lane", "momentary": True})   # the lane selected on MAIN   # handled in the plugin (ordered engine script)
    for n in range(1, 9):
        params.append({"key": "rand_%d" % n, "name": "Randomise %d" % n, "momentary": True})
    params.append({"key": "all_drum", "name": "All Drum", "momentary": True})   # every lane to DRUM mode (handled in the plugin)
    for k, tgt, d in (("sel_prev", "sel", -1), ("sel_next", "sel", 1), ("sel_div_prev", "sel_div", -1), ("sel_div_next", "sel_div", 1)):
        params.append({"key": k, "name": k, "momentary": True, "step_of": tgt, "step_delta": d})
    for n in range(1, 9):
        for cap in GRID_CAPS:
            for s in range(cap):
                params.append({"key": "g%d_%d_%d" % (n, cap, s), "name": "G%d.%d.%d" % (n, cap, s), "options": grid_opts(cap), "default": 0})
    for cap in CIRCLE_CAPS:
        for s in range(cap):
            params.append({"key": "c%d_%d" % (cap, s), "name": "C%d.%d" % (cap, s), "options": CELL_OPTS, "default": 0})
    for p in params:   # bank load/save are buttons: spring back after a press
        if p["key"] in ("preset_load", "preset_save"):
            p["momentary"] = True
            p.pop("access", None)
    params.append({"key": "cc_ch", "name": "Control Ch",
                   "options": ["OFF"] + [str(c) for c in range(1, 17)], "default": 16})   # wrapper-only, after every engine key
    # TO CLIP (1.4.0), wrapper-only, after cc_ch
    params.append({"key": "to_clip", "name": "To Clip", "momentary": True})
    params.append({"key": "clip_bars", "name": "Clip Len", "options": ["1 BAR", "2 BARS", "4 BARS", "8 BARS"], "default": 2})
    params.append({"key": "clip_lanes", "name": "Clip Lanes",
                   "options": ["ALLE", "VERTEILT"] + ["LANE %d" % n for n in range(1, 9)], "default": 0})
    params.append({"key": "clip_status", "name": "Clip", "min": 0, "max": 1})
    json.dump({"name": "Euclidier", "params": params}, open(os.path.join(HERE, "params.json"), "w"), indent=1)
    return len(params)


VER = 'sub="EUCLIDIER 1.4"'


def layout():
    o = []
    a = o.append
    theme = open(os.path.join(HERE, "layout.theme")).read().rstrip()
    a(theme)
    a("")

    def band():
        a('button cx=640 cy=118 w=210 h=60 label="TO CLIP" key=to_clip')
        a('button cx=880 cy=118 w=250 h=58 label="DRUM MODE ALL" key=all_drum')
        a('button cx=1140 cy=118 w=240 h=58 label="RANDOMISE ALL" key=rand_all')

    # ---- DETAIL
    a("[tab LANES]")
    a('#@title text="LANES" ' + VER)
    band()
    a('#@frame x=20 y=156 w=606 h=550 title="PATTERN"')
    a('button cx=532 cy=660 w=170 h=56 label="RANDOMISE" key=rand_sel')
    a('stepper cx=331 cy=218 w=340 h=52 label="" key=sel prev=sel_prev next=sel_next label_align=center')
    a('art file="images/circle_guide.png" x=%d y=%d w=%d h=%d fit=stretch' % (CCX - CIRC_BOX // 2, CCY - CIRC_BOX // 2, CIRC_BOX, CIRC_BOX))
    for cap in CIRCLE_CAPS:
        r = circle_dot_r(cap)
        for s in range(cap):
            x, y = circle_pos(cap, s)
            a('picture x=%d y=%d w=%d h=%d key=c%d_%d files=",%s"'
              % (round(x - r), round(y - r), 2 * r + 2, 2 * r + 2, cap, s, ",".join("images/dot_%d_%s.png" % (cap, k) for k in CELL_FILES)))
    a('#@frame x=640 y=156 w=620 h=550 title="SPUR"')
    cols, rows = (760, 950, 1140), (222, 362, 502)
    knobs = ["steps", "fill", "shift", "loop", "gate", "vel", "velh", "note", "ch"]
    names = ["STEPS", "FILL", "SHIFT", "LOOP", "GATE", "VELOCITY", "HUMANIZE", "NOTE", "MID CH."]
    for i, (k, nm) in enumerate(zip(knobs, names)):
        a('knob cx=%d cy=%d r=30 label="%s" key=sel_%s' % (cols[i % 3], rows[i // 3], nm, k))
    a('#@text cx=790 cy=630 label="DIV" size=18 color=sub')
    a('stepper cx=790 cy=664 w=250 h=48 label="" key=sel_div prev=sel_div_prev next=sel_div_next label_align=center')
    a('#@text cx=1040 cy=630 label="MODE" size=18 color=sub')
    a('enum_h cx=1040 cy=664 label="" key=sel_mode sw=92 sh=48')
    a('#@text cx=1180 cy=630 label="ON" size=18 color=sub')
    a('toggle cx=1180 cy=664 label="" key=sel_enable img=images/lamp44_off.png img_on=images/lamp44_on.png')
    a('qlinks "LANES" = sel_steps,sel_fill,sel_shift,sel_loop,sel_gate,sel_vel,sel_note,sel_ch')
    a("")
    # ---- LANES
    a("[tab ALL]")
    a('#@title text="ALL" ' + VER)
    band()
    a('#@frame x=20 y=156 w=1240 h=550 title="LANES"')
    a('#@text cx=1024 cy=176 label="FILL" size=22 color=sub')   # fork: column title of the FILL readouts
    for n in range(1, 9):
        cy = ROW0 + (n - 1) * ROW_PITCH
        a('#@text cx=50 cy=%d label="%d" size=26 color=sub' % (cy, n))
        a('toggle cx=110 cy=%d label="" key=l%d_enable img=images/lamp44_off.png img_on=images/lamp44_on.png' % (cy, n))
        for cap in GRID_CAPS:
            pitch, cw = grid_geometry(cap)
            for s in range(cap):
                x = GX0 + int(round(s * pitch))
                a('picture x=%d y=%d w=%d h=%d key=g%d_%d_%d files=",%s"'
                  % (x, cy - CELL_H // 2, cw, CELL_H, n, cap, s, ",".join("images/cell_%d_%s.png" % (cap, k) for k in CELL_FILES[:len(grid_opts(cap)) - 1])))
        a('button cx=1150 cy=%d w=190 h=50 label="RANDOMISE" key=rand_%d' % (cy, n))
        a('readout cx=1024 cy=%d w=56 h=44 label="" key=l%d_fill tsize=26' % (cy, n))   # fork: the FILL the ALL page's Q-Links turn
    a('qlinks "ALL" = ' + ",".join("l%d_fill" % n for n in range(1, 9)))   # knobs only on the Q-Links (fork)
    a("")
    # ---- SETUP (fork): engine preset bank, the CC control channel, TO CLIP
    a("[tab SETUP]")
    a('#@title text="SETUP" ' + VER)
    a('#@frame x=20 y=156 w=520 h=550 title="PRESET BANK"')
    a('knob cx=280 cy=300 r=54 label="PRESET" key=preset')
    a('button cx=165 cy=540 w=200 h=80 label="LOAD" key=preset_load')
    a('button cx=395 cy=540 w=200 h=80 label="SAVE" key=preset_save')
    a('#@frame x=556 y=156 w=704 h=270 title="CLIP"')
    a('button cx=700 cy=246 w=210 h=60 label="TO CLIP" key=to_clip')
    a('popup cx=935 cy=246 w=200 h=64 label="" key=clip_bars')
    a('#@text cx=935 cy=294 label="CLIP LEN" size=20 color=sub')
    a('popup cx=1148 cy=246 w=196 h=64 label="" key=clip_lanes')
    a('#@text cx=1148 cy=294 label="CLIP LANES" size=20 color=sub')
    a('readout cx=908 cy=372 w=660 h=52 label="" key=clip_status tsize=26 tcolor=f4ecff')
    a('#@frame x=556 y=438 w=704 h=268 title="MIDI CONTROL"')
    a('knob cx=690 cy=530 r=46 label="CONTROL CH" key=cc_ch')
    a('#@text cx=1010 cy=500 label="CC 10-89: LANE-PARAMETER" size=20 color=sub')
    a('#@text cx=1010 cy=540 label="CC 100-104: PRESET, LOAD, SAVE, RAND" size=20 color=sub')
    a('#@text cx=1010 cy=580 label="CC 105 / 106: TO CLIP / CLIP LEN" size=20 color=sub')
    a('qlinks "SETUP" = preset,cc_ch,clip_bars,clip_lanes')
    a("")
    return "\n".join(o) + "\n"


if __name__ == "__main__":
    make_images()
    n = make_params()
    open(os.path.join(HERE, "layout.conf"), "w").write(layout())
    print("params:", n, "images:", len(os.listdir(IMG)))
