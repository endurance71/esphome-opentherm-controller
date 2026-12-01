#!/usr/bin/env python3
"""Component values of the OpenTherm gateway, checked against the
OpenTherm Protocol Specification v2.2 (section 3.2 / 3.3).

Run: python3 hardware/design_calc.py   (prints every level and exits 1 on a violation)

Spec limits used (thermostat = master = this board's boiler port):
  master low voltage   <= 7 V            master high voltage   15..18 V
  slave low current    5..9 mA           slave high current    17..23 mA
  master current threshold 11.5..14.5 mA (nominal 13 mA)
  slave voltage threshold   9.5..12.5 V  (nominal 11 V)
  room unit own consumption <= 5 mA, line idle = low voltage, low current
"""
import sys

ok = True
def check(name, value, lo, hi, unit):
    global ok
    good = lo <= value <= hi
    ok &= good
    print(f"  {'ok ' if good else 'BAD'} {name:44s} {value:8.3f} {unit}   [{lo} .. {hi}]")

VREF = 2.495           # TL431 / CJ431 reference
VBE = 0.65             # MMBT3904 base-emitter
VF_BAS40 = 0.42        # BAS40 Schottky at 20 mA (datasheet ~0.38 V at 10 mA, ~0.5 V at 40 mA)

print("== Boiler port (master PHY, isolated) ==")
# Line -> TVS -> Schottky bridge (BAS40-04 x2) -> BP / BN.
# TL431 clamp: cathode BP, anode LGND; RS from LGND to BN carries the line current.
RS = 22.0
RTOP, RBOT, RP = 51e3, 10e3, 10e3          # REF divider, RP switched in by the TX opto
RA, RB = 200e3, 22e3                         # reference tap REF -> IN- -> BN
I_TAP = (VREF + 0.4) / (RA + RB)             # approx, REF node to BN (s ~ 0.4 V)
def clamp(rtop):
    return VREF + rtop * (VREF / RBOT + I_TAP)
VK_HI = clamp(RTOP)
VK_LO = clamp(1 / (1 / RTOP + 1 / RP)) + 0.08   # + opto Vce(sat) share
for label, i in (("high, slave idle 9 mA", 9e-3),):
    check(f"line high voltage ({label})", VK_HI + i * RS + 2 * VF_BAS40, 15, 18, "V")
check("line high voltage (slave idle 5 mA)", VK_HI + 5e-3 * RS + 2 * 0.36, 15, 18, "V")
check("line low voltage (slave active 23 mA)", VK_LO + 23e-3 * RS + 2 * 0.5, 0, 7, "V")
check("line low voltage (slave idle 9 mA)", VK_LO + 9e-3 * RS + 2 * VF_BAS40, 0, 7, "V")

# Current detector: LM393 (supply from BP via 1k, ground BN), IN+ = LGND via RF, IN- = k*(VREF+s).
# Output OFF (high-Z) when IN+ > IN-  ->  NPN on via RBASE from BP -> opto LED on (returns via RS).
# Output ON (sinks to BN) in the low-current state: RBASE current bypasses RS.
RF, RH, RBASE, RLED = 10e3, 470e3, 47e3, 1.5e3
I_LM393 = 0.4e-3                              # both comparators, bypasses RS
k = RB / (RA + RB)
def thresholds(vk):
    # s = voltage across RS (= current through RS * RS)
    a, b = RH / (RF + RH), RF / (RF + RH)
    # low state: Vout ~ 0.1 V. IN+ = a*s + b*0.1 > k*(VREF+s)
    s_r = (k * VREF - b * 0.1) / (a - k)
    # high state: Vout = s + VBE. IN+ = a*s + b*(s+VBE) = s + b*VBE < k*(VREF+s)
    s_f = (k * VREF - b * VBE) / (1 - k)
    bypass_lo = I_LM393 + I_TAP + (vk - 0.1) / RBASE
    bypass_hi = I_LM393 + I_TAP
    return s_r / RS + bypass_lo, s_f / RS + bypass_hi
up, down = thresholds(VK_LO)          # slave talks while the master holds the line low
check("rising current threshold (line current)", up * 1e3, 11.5, 14.5, "mA")
check("falling current threshold (line current)", down * 1e3, 11.5, 14.5, "mA")
check("hysteresis", (up - down) * 1e3, 0.3, 2.0, "mA")
up_h, down_h = thresholds(VK_HI)
check("rising threshold while line is high", up_h * 1e3, 11.5, 14.5, "mA")

# TL431 current: what is left of the line current after the other loads
def tl431_current(i_line, vk, led_on):
    others = vk / (RTOP + RBOT) + I_LM393 + I_TAP
    if led_on:
        others += (vk - 1.2 - 0.1) / RLED + (vk - VBE) / RBASE
    else:
        others += (vk - 0.1) / RBASE
    return i_line - others
check("TL431 cathode current, 5 mA line, high V", tl431_current(5e-3, VK_HI, False) * 1e3, 1.0, 100, "mA")
check("TL431 cathode current, 5 mA line, low V", tl431_current(5e-3, VK_LO, False) * 1e3, 1.0, 100, "mA")
check("TL431 cathode current, 17 mA line, LED on", tl431_current(17e-3, VK_LO, True) * 1e3, 1.0, 100, "mA")
check("TL431 dissipation, 23 mA at low V", 23e-3 * VK_LO * 1e3, 0, 200, "mW")
check("TL431 dissipation, 9 mA at high V", 9e-3 * VK_HI * 1e3, 0, 200, "mW")
check("own consumption without TL431 (spec <=5 mA)", (5e-3 - tl431_current(5e-3, VK_HI, False)) * 1e3, 0, 5, "mA")
check("RX opto LED current at low V", (VK_LO - 1.2 - 0.1) / RLED * 1e3, 1.5, 10, "mA")
check("RX opto LED current at high V", (VK_HI - 1.2 - 0.1) / RLED * 1e3, 1.5, 12, "mA")
# TX opto: on = idle (low voltage). It carries the RP current.
check("TX opto collector current (low V)", (VK_LO - VREF) / RP * 1e3, 0.05, 1.0, "mA")
check("TX opto LED current (3V3, 330R, Vf 1.2)", (3.3 - 1.2 - 0.05) / 330 * 1e3, 3, 10, "mA")
# Edge rate: line capacitance charged by the minimum slave current
C_LINE = 4.7e-9 + 1.0e-9 + 0.4e-9       # LM393 supply cap (via 1k), TVS, bridge/misc
check("rise time low->high at 5 mA (spec <= 50 us)", C_LINE * (VK_HI - VK_LO) / 5e-3 * 1e6, 0, 50, "us")

print("== Thermostat port (slave PHY, from a 24 V boost) ==")
V24 = 1.233 * (1 + 220e3 / 12e3)              # TPS61040 feedback 220k / 12k
check("boost output", V24, 23, 25, "V")
RSS = 100.0
R1, R2, R3 = 6.8e3, 10e3, 2.2e3            # Vset divider; R3 switched to GND by a FET (GPIO high = idle)
vset_hi = 3.3 * R2 / (R1 + R2)
r23 = 1 / (1 / R2 + 1 / R3)
vset_lo = 3.3 * r23 / (R1 + r23)
check("idle (low) current", vset_lo / RSS * 1e3, 5, 9, "mA")
check("active (high) current", vset_hi / RSS * 1e3, 17, 23, "mA")
R_PTC = 30.0                                  # nSMD005 worst case at room temperature
check("compliance: max thermostat voltage at 20 mA", V24 - 20e-3 * (RSS + R_PTC) - 0.3, 18.0, 30, "V")
check("FET dissipation, thermostat 7 V, 20 mA", (V24 - 7 - 20e-3 * (RSS + R_PTC)) * 20e-3 * 1e3, 0, 400, "mW")
RT1, RT2 = 100e3, 10e3                        # TN divider
RR1, RR2 = 20e3, 10e3                         # reference
vref_t = 3.3 * RR2 / (RR1 + RR2)
tn_th = vref_t * (RT1 + RT2) / RT2
check("thermostat voltage threshold (V24 - TN), idle current", V24 - 7e-3 * R_PTC - tn_th, 9.5, 12.5, "V")
check("open-circuit voltage at the port (spec <= 42 V)", V24, 0, 42, "V")

print("== ESP side ==")
check("SSR LED current (GPIO 3.3 V, 330R, Vf 1.25)", (3.3 - 1.25) / 330 * 1e3, 3, 10, "mA")
check("WS2812 supply (5 V - 1N4148W)", 5.0 - 0.75, 3.5, 5.3, "V")
check("WS2812 VIH at that supply (0.7 VDD) vs 3.3 V", 0.7 * 4.25, 0, 3.3, "V")

print("ALL OK" if ok else "SPEC VIOLATIONS")
sys.exit(0 if ok else 1)
