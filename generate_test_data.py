#!/usr/bin/env python3
"""Generate a sample ASTERIX .ast file with Cat 34 and Cat 48 records for testing."""
import struct
import math
import random

random.seed(42)


def make_fspec(frn_list):
    max_frn = max(frn_list) if frn_list else 0
    num_bytes = (max_frn + 6) // 7
    fspec = [0] * num_bytes
    for frn in frn_list:
        byte_idx = (frn - 1) // 7
        bit_pos = (frn - 1) % 7
        fspec[byte_idx] |= (0x80 >> bit_pos)
    for i in range(len(fspec) - 1):
        fspec[i] |= 0x01  # FX bit
    return bytes(fspec)


def make_cat48_record(sac, sic, time_s, rho_nm, theta_deg, mode3a, fl, callsign="", addr=0, gs_kt=0, hdg_deg=0, track_num=0):
    frns = [1, 2, 3, 4, 5, 6]
    fields = b""
    # I010
    fields += struct.pack('BB', sac, sic)
    # I140
    tod = int(time_s * 128) & 0xFFFFFF
    fields += struct.pack('>I', tod)[1:]
    # I020
    fields += bytes([0x62])  # SSR+PSR, no FX
    # I040
    rho_raw = int(rho_nm * 256)
    theta_raw = int(theta_deg * 65536 / 360.0)
    fields += struct.pack('>HH', rho_raw & 0xFFFF, theta_raw & 0xFFFF)
    # I070
    a = int(mode3a[0]) if len(mode3a) > 0 else 0
    b = int(mode3a[1]) if len(mode3a) > 1 else 0
    c = int(mode3a[2]) if len(mode3a) > 2 else 0
    d = int(mode3a[3]) if len(mode3a) > 3 else 0
    code = (a << 9) | (b << 6) | (c << 3) | d
    fields += struct.pack('>H', code)
    # I090
    fl_raw = int(fl * 4)
    fields += struct.pack('>H', fl_raw & 0x3FFF)

    if callsign:
        frns.append(9)
        encoded = 0
        for ch in callsign.ljust(8)[:8]:
            if 'A' <= ch <= 'Z':
                val = ord(ch) - 64
            elif '0' <= ch <= '9':
                val = ord(ch)
            else:
                val = 32
            encoded = (encoded << 6) | val
        fields += struct.pack('>Q', encoded)[2:]

    if addr:
        frns.insert(frns.index(9) if 9 in frns else len(frns), 8)
        fields_before_callsign = fields[:fields.__len__()]
        addr_bytes = struct.pack('>I', addr)[1:]
        # Need to insert addr before callsign - rebuild
        fields_list = list(fields)
        # Actually let's just rebuild properly
        pass

    if track_num:
        frns.append(11)
        fields += struct.pack('>H', track_num & 0x0FFF)

    if gs_kt > 0:
        frns.append(13)
        gs_raw = int(gs_kt / 3600 / (2**-14))
        hdg_raw = int(hdg_deg * 65536 / 360.0)
        fields += struct.pack('>HH', gs_raw & 0xFFFF, hdg_raw & 0xFFFF)

    fspec = make_fspec(frns)
    return fspec + fields


def make_cat34_record(sac, sic, msg_type, time_s, sector_deg):
    frns = [1, 2, 3, 4]
    fields = b""
    # I010
    fields += struct.pack('BB', sac, sic)
    # I000
    fields += struct.pack('B', msg_type)
    # I030
    tod = int(time_s * 128) & 0xFFFFFF
    fields += struct.pack('>I', tod)[1:]
    # I020
    sector_raw = int(sector_deg * 256 / 360.0)
    fields += struct.pack('B', sector_raw & 0xFF)

    fspec = make_fspec(frns)
    return fspec + fields


def make_data_block(cat, records):
    all_records = b''.join(records)
    length = 3 + len(all_records)
    return struct.pack('B', cat) + struct.pack('>H', length) + all_records


def main():
    cat34_records = []
    for i in range(10):
        time_s = 36000 + i * 4.0
        sector = i * 36.0
        rec = make_cat34_record(25, 100, 2, time_s, sector)
        cat34_records.append(rec)

    cat48_records = []
    targets = [
        {"callsign": "AFR1234", "mode3a": "1234", "rho": 80, "theta": 45, "fl": 350, "gs": 450, "hdg": 90, "track": 101},
        {"callsign": "BAW567", "mode3a": "5670", "rho": 120, "theta": 120, "fl": 280, "gs": 480, "hdg": 180, "track": 102},
        {"callsign": "DLH890", "mode3a": "7001", "rho": 50, "theta": 200, "fl": 150, "gs": 380, "hdg": 270, "track": 103},
        {"callsign": "EZY456", "mode3a": "4567", "rho": 150, "theta": 300, "fl": 400, "gs": 500, "hdg": 350, "track": 104},
        {"callsign": "RYR789", "mode3a": "7654", "rho": 90, "theta": 160, "fl": 320, "gs": 420, "hdg": 45, "track": 105},
        {"callsign": "THY321", "mode3a": "3210", "rho": 200, "theta": 80, "fl": 380, "gs": 460, "hdg": 135, "track": 106},
        {"callsign": "UAE100", "mode3a": "1000", "rho": 60, "theta": 250, "fl": 410, "gs": 490, "hdg": 200, "track": 107},
        {"callsign": "SWR432", "mode3a": "4321", "rho": 110, "theta": 330, "fl": 290, "gs": 440, "hdg": 310, "track": 108},
        {"callsign": "", "mode3a": "6543", "rho": 180, "theta": 15, "fl": 190, "gs": 350, "hdg": 60, "track": 109},
        {"callsign": "", "mode3a": "2100", "rho": 70, "theta": 270, "fl": 250, "gs": 400, "hdg": 225, "track": 110},
    ]

    for scan in range(5):
        for t in targets:
            time_s = 36000 + scan * 4.0 + random.uniform(0, 0.5)
            rho = t["rho"] + random.uniform(-2, 2)
            theta = t["theta"] + random.uniform(-0.5, 0.5) + scan * 0.1
            fl = t["fl"] + random.uniform(-1, 1)
            rec = make_cat48_record(
                25, 100, time_s, rho, theta,
                t["mode3a"], fl, t["callsign"],
                gs_kt=t["gs"], hdg_deg=t["hdg"], track_num=t["track"]
            )
            cat48_records.append(rec)

    data = b""
    # Interleave cat34 and cat48 blocks
    c48_idx = 0
    for i, c34 in enumerate(cat34_records):
        data += make_data_block(34, [c34])
        chunk = cat48_records[c48_idx:c48_idx + 5]
        if chunk:
            data += make_data_block(48, chunk)
        c48_idx += 5

    outpath = "test_data.ast"
    with open(outpath, "wb") as f:
        f.write(data)
    print(f"Generated {outpath}: {len(data)} bytes")
    print(f"  Cat 34 records: {len(cat34_records)}")
    print(f"  Cat 48 records: {len(cat48_records)}")


if __name__ == "__main__":
    main()
