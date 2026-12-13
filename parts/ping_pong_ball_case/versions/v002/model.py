"""Ping pong ball case — see brief.md.

Two pieces laid out side by side in print orientation:
  base (left):  flat bottom on bed, open end up
  lid  (right): flat top on bed, open end up
"""
import math

import cadquery as cq

# --- Parameters (mm) ---
BALL_D_MAX = 40.6        # mm, largest legal "40+" ball
BALL_CLEAR = 0.4         # mm, per side, loose drop-in fit
SPIGOT_WALL = 2.4        # mm, base wall around the cavity at the spigot
SKIRT_WALL = 2.0         # mm, lid skirt wall
SKIRT_FIT = 0.25         # mm, per side, lid skirt over spigot (sliding fit)
END_WALL = 2.4           # mm, base floor and lid top thickness
BASE_CAVITY_DEPTH = 28.0 # mm, how deep the ball sits in the base
SPIGOT_H = 9.0           # mm, height of the spigot the lid slides over
LEDGE_GAP = 0.3          # mm, gap between spigot top and lid ledge when closed
BED_GAP = 8.0            # mm, space between the two pieces on the bed
CHAMFER = 0.6            # mm, outer edges and lead-ins (bed edge: fights elephant's foot)
RIM_CHAMFER = 0.4        # mm, base cavity rim

# Twist lock (bayonet): 2 pins inside the lid skirt, 2 L-slots in the base spigot
PIN_COUNT = 2            # pins, evenly spaced
PIN_W = 4.0              # mm, pin width around the circumference
PIN_H = 3.0              # mm, pin height along the axis
PIN_DEPTH = 0.9          # mm, how far a pin sticks inward
PIN_FROM_EDGE = 1.5      # mm, from skirt opening to pin
PIN_CLEAR = 0.2          # mm, per side, pin in slot
LOCK_ANGLE = 35.0        # deg, twist from entry to locked
DETENT_DEG = 3.0         # deg, width of the ridge the pin clicks over
DETENT_H = 0.45          # mm, ridge height; pin rides over it by DETENT_H - PIN_CLEAR

# --- Derived ---
CAV_R = BALL_D_MAX / 2 + BALL_CLEAR          # cavity radius
R_SPIGOT = CAV_R + SPIGOT_WALL               # spigot outer radius
R_SKIRT_IN = R_SPIGOT + SKIRT_FIT            # lid bore radius
R_OUT = R_SKIRT_IN + SKIRT_WALL              # outer radius of both pieces
H_BASE = END_WALL + BASE_CAVITY_DEPTH        # base total height
Z_SHOULDER = H_BASE - SPIGOT_H               # where the spigot starts
LID_CAVITY = 2 * CAV_R - BASE_CAVITY_DEPTH - LEDGE_GAP
H_LID = END_WALL + LID_CAVITY + LEDGE_GAP + SPIGOT_H
SLOT_DEPTH = PIN_DEPTH - SKIRT_FIT + PIN_CLEAR   # radial slot depth: pin tip clears slot floor by PIN_CLEAR


def deg(arc_mm, radius):
    """Arc length at a radius -> degrees."""
    return math.degrees(arc_mm / radius)


def ring_sector(r_in, r_out, z0, h, a_start, a_span):
    """Annular sector between radii, from angle a_start spanning a_span (deg)."""
    outer = cq.Solid.makeCylinder(r_out, h, cq.Vector(0, 0, z0), cq.Vector(0, 0, 1), a_span)
    inner = cq.Solid.makeCylinder(r_in, h, cq.Vector(0, 0, z0), cq.Vector(0, 0, 1), a_span)
    return outer.cut(inner).rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), a_start)


def revolve(profile):
    """Revolve an (r, z) profile around the Z axis."""
    return cq.Workplane("XZ").polyline(profile).close().revolve(360, (0, 0, 0), (0, 1, 0))


def make_base():
    c, rc = CHAMFER, RIM_CHAMFER
    profile = [
        (0, 0),
        (R_OUT - c, 0),
        (R_OUT, c),                      # bed edge chamfer
        (R_OUT, Z_SHOULDER - c),
        (R_OUT - c, Z_SHOULDER),         # shoulder chamfer
        (R_SPIGOT, Z_SHOULDER),
        (R_SPIGOT, H_BASE - c),
        (R_SPIGOT - c, H_BASE),          # spigot lead-in
        (CAV_R + rc, H_BASE),
        (CAV_R, H_BASE - rc),            # cavity rim
        (CAV_R, END_WALL),
        (0, END_WALL),
    ]
    base = revolve(profile)

    # L-slots, locking clockwise seen from above: enter at 0 deg, turn to -LOCK_ANGLE
    slot_w = deg(PIN_W + 2 * PIN_CLEAR, R_SPIGOT)
    z_slot = Z_SHOULDER + PIN_FROM_EDGE - PIN_CLEAR
    h_slot = PIN_H + 2 * PIN_CLEAR
    r_cut_in = R_SPIGOT - SLOT_DEPTH
    r_cut_out = R_SPIGOT + 1.0
    ridge_start = -LOCK_ANGLE + slot_w / 2
    for i in range(PIN_COUNT):
        a0 = i * 360 / PIN_COUNT
        cuts = [
            # vertical entry, from the slot up through the spigot top
            ring_sector(r_cut_in, r_cut_out, z_slot, H_BASE - z_slot + 1, a0 - slot_w / 2, slot_w),
            # locked pocket
            ring_sector(r_cut_in, r_cut_out, z_slot, h_slot, a0 - LOCK_ANGLE - slot_w / 2, slot_w),
            # travel between ridge and entry
            ring_sector(r_cut_in, r_cut_out, z_slot, h_slot,
                        a0 + ridge_start + DETENT_DEG, LOCK_ANGLE - DETENT_DEG),
            # shallower cut over the ridge, so the pin clicks over it
            ring_sector(r_cut_in + DETENT_H, r_cut_out, z_slot, h_slot, a0 + ridge_start, DETENT_DEG),
        ]
        for c in cuts:
            base = base.cut(c)
    return base


def make_lid():
    # print orientation: top face on the bed (z=0), skirt opening up
    z_ledge = END_WALL + LID_CAVITY
    c = CHAMFER
    profile = [
        (0, 0),
        (R_OUT - c, 0),
        (R_OUT, c),                      # bed edge chamfer (outside top of the closed case)
        (R_OUT, H_LID - c),
        (R_OUT - c, H_LID),              # skirt outer edge
        (R_SKIRT_IN + c, H_LID),
        (R_SKIRT_IN, H_LID - c),         # skirt lead-in
        (R_SKIRT_IN, z_ledge),
        (CAV_R, z_ledge),
        (CAV_R, END_WALL),
        (0, END_WALL),
    ]
    lid = revolve(profile)

    # pins on the skirt's inner wall, near the opening (top, in print orientation)
    pin_w = deg(PIN_W, R_SKIRT_IN)
    z_pin = H_LID - PIN_FROM_EDGE - PIN_H
    for i in range(PIN_COUNT):
        a0 = i * 360 / PIN_COUNT
        lid = lid.union(ring_sector(R_SKIRT_IN - PIN_DEPTH, R_SKIRT_IN + 0.5, z_pin, PIN_H, a0 - pin_w / 2, pin_w))
    return lid


offset = R_OUT + BED_GAP / 2
base = make_base().translate((-offset, 0, 0))
lid = make_lid().translate((offset, 0, 0))

result = base.add(lid)
