"""Deterministic UUIDs shared by gen_schematic.py and gen_pcb.py."""
import uuid
ns = uuid.UUID('6b1f3c1e-0f7e-4d1a-9a35-5d2f0e1c7a10')
def uid(*k): return str(uuid.uuid5(ns, '/'.join(map(str, k))))
def symbol_uuid(ref, unit=1): return uid('sym', ref, unit)
