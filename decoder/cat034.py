import struct


def _decode_i010(data, offset):
    sac = data[offset]
    sic = data[offset + 1]
    return {'I010': {'SAC': sac, 'SIC': sic}}, offset + 2


def _decode_i000(data, offset):
    msg_type = data[offset]
    types = {1: 'North Marker', 2: 'Sector Crossing', 3: 'Geographical Filtering',
             4: 'Jamming Strobe', 5: 'Solar Storm', 6: 'SSR Jamming Strobe',
             7: 'Mode S Jamming Strobe'}
    return {'I000': {
        'Message Type': types.get(msg_type, f'Unknown ({msg_type})'),
        'Code': msg_type
    }}, offset + 1


def _decode_i030(data, offset):
    val = (data[offset] << 16) | (data[offset + 1] << 8) | data[offset + 2]
    time_of_day = val / 128.0
    h = int(time_of_day // 3600)
    m = int((time_of_day % 3600) // 60)
    s = time_of_day % 60
    return {'I030': {
        'Time of Day (s)': round(time_of_day, 3),
        'Time': f'{h:02d}:{m:02d}:{s:06.3f}'
    }}, offset + 3


def _decode_i020(data, offset):
    sector = data[offset] * 360.0 / 256.0
    return {'I020': {'Sector Number (deg)': round(sector, 2)}}, offset + 1


def _decode_i041(data, offset):
    val = struct.unpack('>H', data[offset:offset + 2])[0]
    rot_speed = val / 128.0
    return {'I041': {'Antenna Rotation Speed (s/rev)': round(rot_speed, 3)}}, offset + 2


def _decode_i050(data, offset):
    primary = data[offset]
    offset += 1
    result = {}
    if primary & 0x80:  # COM
        com = data[offset]
        result['COM'] = {
            'NOGO': {0: 'System operational', 1: 'System degraded',
                     2: 'NOGO', 3: 'Testing'}.get((com >> 5) & 0x03, 'Unknown'),
            'RDPC': 'Chain 2' if (com >> 4) & 1 else 'Chain 1',
            'RDPR': 'Reset' if (com >> 3) & 1 else 'Default',
            'OVL RDP': 'Overload' if (com >> 2) & 1 else 'No overload',
            'OVL XMT': 'Overload' if (com >> 1) & 1 else 'No overload',
            'MSC': 'Connected' if com & 1 else 'Disconnected'
        }
        offset += 1
    if primary & 0x40:  # PSR
        psrbytes = data[offset:offset + 2] if offset + 2 <= len(data) else b'\x00\x00'
        psr_val = struct.unpack('>H', psrbytes)[0]
        result['PSR'] = {
            'ANT': 'Antenna 2' if (psr_val >> 15) & 1 else 'Antenna 1',
            'CH-A/B': {0: 'No channel', 1: 'Channel A', 2: 'Channel B', 3: 'Invalid'}.get(
                (psr_val >> 13) & 0x03, 'Unknown'),
            'OVL': 'Overload' if (psr_val >> 12) & 1 else 'No overload',
            'MSC': 'Connected' if (psr_val >> 11) & 1 else 'Disconnected'
        }
        offset += 2
    if primary & 0x20:  # SSR
        ssr = data[offset]
        result['SSR'] = {
            'ANT': 'Antenna 2' if (ssr >> 7) & 1 else 'Antenna 1',
            'CH-A/B': {0: 'No channel', 1: 'Channel A', 2: 'Channel B', 3: 'Invalid'}.get(
                (ssr >> 5) & 0x03, 'Unknown'),
            'OVL': 'Overload' if (ssr >> 4) & 1 else 'No overload',
            'MSC': 'Connected' if (ssr >> 3) & 1 else 'Disconnected'
        }
        offset += 1
    if primary & 0x10:  # MDS
        mds = data[offset:offset + 2] if offset + 2 <= len(data) else b'\x00\x00'
        mds_val = struct.unpack('>H', mds)[0]
        result['MDS'] = {
            'ANT': 'Antenna 2' if (mds_val >> 15) & 1 else 'Antenna 1',
            'CH-A/B': {0: 'No channel', 1: 'Channel A', 2: 'Channel B', 3: 'Invalid'}.get(
                (mds_val >> 13) & 0x03, 'Unknown'),
            'OVL SUR': 'Overload' if (mds_val >> 12) & 1 else 'No overload',
            'MSC': 'Connected' if (mds_val >> 11) & 1 else 'Disconnected',
            'SCF': 'Channel 2' if (mds_val >> 10) & 1 else 'Channel 1',
            'DLF': 'Channel 2' if (mds_val >> 9) & 1 else 'Channel 1',
            'OVL SCF': 'Overload' if (mds_val >> 8) & 1 else 'No overload',
            'OVL DLF': 'Overload' if (mds_val >> 7) & 1 else 'No overload'
        }
        offset += 2
    return {'I050': result}, offset


def _decode_i060(data, offset):
    primary = data[offset]
    offset += 1
    result = {}
    if primary & 0x80:  # COM
        com = data[offset]
        result['COM'] = {
            'RED RDP': (com >> 4) & 0x07,
            'RED XMT': (com >> 1) & 0x07
        }
        offset += 1
    if primary & 0x40:  # PSR
        psr = data[offset]
        result['PSR'] = {
            'POL': 'Circular' if (psr >> 5) & 1 else 'Linear',
            'RED RAD': (psr >> 2) & 0x07,
            'STC': {0: 'STC Map 1', 1: 'STC Map 2', 2: 'STC Map 3', 3: 'STC Map 4'}.get(psr & 0x03, 'Unknown')
        }
        offset += 1
    if primary & 0x20:  # SSR
        ssr = data[offset]
        result['SSR'] = {'RED RAD': (ssr >> 2) & 0x07}
        offset += 1
    if primary & 0x10:  # MDS
        mds = data[offset]
        result['MDS'] = {
            'RED RAD': (mds >> 2) & 0x07,
            'CLU': 'Autonomous' if mds & 0x01 else 'Non-autonomous'
        }
        offset += 1
    return {'I060': result}, offset


def _decode_i070(data, offset):
    rep = data[offset]
    offset += 1
    counts = []
    for _ in range(rep):
        if offset + 2 > len(data):
            break
        typ = (data[offset] >> 3) & 0x1F
        counter = ((data[offset] & 0x07) << 8) | data[offset + 1]
        type_names = {0: 'No detection', 1: 'PSR', 2: 'SSR', 3: 'SSR+PSR',
                      4: 'ModeS All-Call', 5: 'ModeS Roll-Call',
                      6: 'ModeS All-Call+PSR', 7: 'ModeS Roll-Call+PSR'}
        counts.append({
            'Type': type_names.get(typ, f'Type {typ}'),
            'Counter': counter
        })
        offset += 2
    return {'I070': {'Message Counts': counts}}, offset


def _decode_i100(data, offset):
    rho_s = struct.unpack('>H', data[offset:offset + 2])[0] / 256.0
    rho_e = struct.unpack('>H', data[offset + 2:offset + 4])[0] / 256.0
    theta_s = struct.unpack('>H', data[offset + 4:offset + 6])[0] * 360.0 / 65536.0
    theta_e = struct.unpack('>H', data[offset + 6:offset + 8])[0] * 360.0 / 65536.0
    return {'I100': {
        'RHO Start (NM)': round(rho_s, 3),
        'RHO End (NM)': round(rho_e, 3),
        'THETA Start (deg)': round(theta_s, 3),
        'THETA End (deg)': round(theta_e, 3)
    }}, offset + 8


def _decode_i110(data, offset):
    val = data[offset]
    filters = {0: 'Invalid', 1: 'Filter for Weather', 2: 'Filter for Jamming',
               3: 'Filter for PSR data', 4: 'Filter for SSR/ModeS data',
               5: 'Filter for SSR/ModeS+PSR data', 6: 'Enhanced surveillance',
               7: 'Filter for PSR+Enhanced'}
    return {'I110': {'Data Filter': filters.get(val, f'Type {val}')}}, offset + 1


def _decode_i120(data, offset):
    h = struct.unpack('>f', data[offset:offset + 4])[0] if offset + 4 <= len(data) else 0
    lat = struct.unpack('>f', data[offset + 4:offset + 8])[0] if offset + 8 <= len(data) else 0
    # Actually I120 is Height/Latitude/Longitude in WGS-84
    height = struct.unpack('>i', data[offset:offset + 4])[0] * 0.01  # in meters?
    lat_val = struct.unpack('>i', data[offset + 4:offset + 8])[0] * (180.0 / (2**23))
    return {'I120': {
        'Height (m)': round(height, 2),
        'Latitude (deg)': round(lat_val, 6)
    }}, offset + 8


def _decode_i090(data, offset):
    range_err = struct.unpack('>h', data[offset:offset + 2])[0]
    range_nm = range_err / 128.0
    az_err = struct.unpack('>h', data[offset + 2:offset + 4])[0] if offset + 4 <= len(data) else 0
    az_deg = az_err * 360.0 / 16384.0
    return {'I090': {
        'Range Error (NM)': round(range_nm, 4),
        'Azimuth Error (deg)': round(az_deg, 4)
    }}, offset + 4


CAT034_DECODERS = {
    1: _decode_i010,
    2: _decode_i000,
    3: _decode_i030,
    4: _decode_i020,
    5: _decode_i041,
    6: _decode_i050,
    7: _decode_i060,
    8: _decode_i070,
    9: _decode_i100,
    10: _decode_i110,
    11: _decode_i120,
    12: _decode_i090,
}


def decode_cat034_record(data, offset, frn_list):
    record = {}
    for frn in sorted(frn_list):
        if frn in CAT034_DECODERS and offset < len(data):
            try:
                fields, offset = CAT034_DECODERS[frn](data, offset)
                record.update(fields)
            except (IndexError, struct.error):
                break
    return record, offset
