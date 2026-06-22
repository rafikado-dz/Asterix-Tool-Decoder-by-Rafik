import struct
import math


def _decode_i010(data, offset):
    sac = data[offset]
    sic = data[offset + 1]
    return {'I010': {'SAC': sac, 'SIC': sic}}, offset + 2


def _decode_i140(data, offset):
    val = (data[offset] << 16) | (data[offset + 1] << 8) | data[offset + 2]
    time_of_day = val / 128.0
    h = int(time_of_day // 3600)
    m = int((time_of_day % 3600) // 60)
    s = time_of_day % 60
    return {'I140': {
        'Time of Day (s)': round(time_of_day, 3),
        'Time': f'{h:02d}:{m:02d}:{s:06.3f}'
    }}, offset + 3


def _decode_i020(data, offset):
    first = data[offset]
    typ_val = (first >> 5) & 0x07
    types = {0: 'No detection', 1: 'PSR', 2: 'SSR', 3: 'SSR+PSR',
             4: 'ModeS All-Call', 5: 'ModeS Roll-Call',
             6: 'ModeS All-Call+PSR', 7: 'ModeS Roll-Call+PSR'}
    sim = (first >> 4) & 0x01
    rdp = (first >> 3) & 0x01
    spi = (first >> 2) & 0x01
    rab = (first >> 1) & 0x01
    result = {
        'TYP': types.get(typ_val, f'Unknown({typ_val})'),
        'SIM': 'Simulated' if sim else 'Actual',
        'RDP': 'Chain 2' if rdp else 'Chain 1',
        'SPI': 'Yes' if spi else 'No',
        'RAB': 'From field monitor' if rab else 'From aircraft transponder'
    }
    offset += 1
    if first & 0x01:
        second = data[offset]
        tst = (second >> 7) & 0x01
        err = (second >> 6) & 0x01
        xpp = (second >> 5) & 0x01
        me = (second >> 4) & 0x01
        mi = (second >> 3) & 0x01
        foe = (second >> 1) & 0x03
        result['TST'] = 'Test target' if tst else 'Real target'
        result['ERR'] = 'Extended range' if err else 'No extended range'
        result['XPP'] = 'X-Pulse present' if xpp else 'No X-Pulse'
        result['ME'] = 'Military emergency' if me else 'No military emergency'
        result['MI'] = 'Military identification' if mi else 'No military identification'
        result['FOE/FRI'] = {0: 'No Mode 4', 1: 'Friendly', 2: 'Unknown', 3: 'No reply'}.get(foe, str(foe))
        offset += 1
    return {'I020': result}, offset


def _decode_i040(data, offset):
    rho_raw = struct.unpack('>H', data[offset:offset + 2])[0]
    theta_raw = struct.unpack('>H', data[offset + 2:offset + 4])[0]
    rho = rho_raw / 256.0
    theta = theta_raw * 360.0 / 65536.0
    theta_rad = math.radians(theta)
    x = rho * math.sin(theta_rad)
    y = rho * math.cos(theta_rad)
    return {'I040': {
        'RHO (NM)': round(rho, 3),
        'THETA (deg)': round(theta, 3),
        'X (NM)': round(x, 3),
        'Y (NM)': round(y, 3)
    }}, offset + 4


def _decode_i070(data, offset):
    val = struct.unpack('>H', data[offset:offset + 2])[0]
    v = (val >> 15) & 0x01
    g = (val >> 14) & 0x01
    l = (val >> 13) & 0x01
    code = val & 0x0FFF
    a = (code >> 9) & 0x07
    b = (code >> 6) & 0x07
    c = (code >> 3) & 0x07
    d = code & 0x07
    return {'I070': {
        'V': 'Not validated' if v else 'Validated',
        'G': 'Garbled' if g else 'Default',
        'L': 'Not from transponder' if l else 'From transponder',
        'Mode-3/A': f'{a}{b}{c}{d}'
    }}, offset + 2


def _decode_i090(data, offset):
    val = struct.unpack('>H', data[offset:offset + 2])[0]
    v = (val >> 15) & 0x01
    g = (val >> 14) & 0x01
    fl_raw = val & 0x3FFF
    if fl_raw & 0x2000:
        fl_raw -= 0x4000
    fl = fl_raw / 4.0
    return {'I090': {
        'V': 'Not validated' if v else 'Validated',
        'G': 'Garbled' if g else 'Default',
        'Flight Level': round(fl, 2),
        'Altitude (ft)': round(fl * 100, 0)
    }}, offset + 2


def _decode_i130(data, offset):
    result = {}
    primary = data[offset]
    offset += 1
    subfield_names = ['SRL', 'SRR', 'SAM', 'PRL', 'PAM', 'RPD', 'APD']
    subfield_sizes = [1, 1, 1, 1, 1, 1, 1]
    for i in range(7):
        if primary & (0x80 >> i):
            if offset < len(data):
                raw = data[offset]
                if subfield_names[i] == 'SRL':
                    result['SRL (deg)'] = round(raw * 360.0 / 256.0, 3)
                elif subfield_names[i] == 'SRR':
                    result['SRR'] = raw
                elif subfield_names[i] == 'SAM':
                    result['SAM (dBm)'] = raw if raw < 128 else raw - 256
                elif subfield_names[i] == 'PRL':
                    result['PRL (deg)'] = round(raw * 360.0 / 256.0, 3)
                elif subfield_names[i] == 'PAM':
                    result['PAM (dBm)'] = raw if raw < 128 else raw - 256
                elif subfield_names[i] == 'RPD':
                    result['RPD (NM)'] = round((raw if raw < 128 else raw - 256) / 256.0, 4)
                elif subfield_names[i] == 'APD':
                    result['APD (deg)'] = round((raw if raw < 128 else raw - 256) * 360.0 / 16384.0, 4)
                offset += subfield_sizes[i]
    return {'I130': result}, offset


def _decode_i220(data, offset):
    addr = (data[offset] << 16) | (data[offset + 1] << 8) | data[offset + 2]
    return {'I220': {'Aircraft Address': f'{addr:06X}'}}, offset + 3


def _decode_i240(data, offset):
    chars = []
    val = 0
    for i in range(6):
        val = (val << 8) | data[offset + i]
    for i in range(8):
        c = (val >> (42 - i * 6)) & 0x3F
        if 1 <= c <= 26:
            chars.append(chr(c + 64))
        elif c == 32:
            chars.append(' ')
        elif 48 <= c <= 57:
            chars.append(chr(c))
        else:
            chars.append(' ')
    callsign = ''.join(chars).strip()
    return {'I240': {'Aircraft Identification': callsign}}, offset + 6


def _decode_i250(data, offset):
    rep = data[offset]
    offset += 1
    mb_data = []
    for _ in range(rep):
        if offset + 8 > len(data):
            break
        mb = data[offset:offset + 7]
        bds1 = (data[offset + 7] >> 4) & 0x0F
        bds2 = data[offset + 7] & 0x0F
        mb_data.append({
            'BDS': f'{bds1},{bds2}',
            'MB Data': mb.hex().upper()
        })
        offset += 8
    return {'I250': {'Mode S MB Data': mb_data, 'REP': rep}}, offset


def _decode_i161(data, offset):
    val = struct.unpack('>H', data[offset:offset + 2])[0]
    track_number = val & 0x0FFF
    return {'I161': {'Track Number': track_number}}, offset + 2


def _decode_i042(data, offset):
    x_raw = struct.unpack('>h', data[offset:offset + 2])[0]
    y_raw = struct.unpack('>h', data[offset + 2:offset + 4])[0]
    x = x_raw / 128.0
    y = y_raw / 128.0
    return {'I042': {
        'X (NM)': round(x, 3),
        'Y (NM)': round(y, 3)
    }}, offset + 4


def _decode_i200(data, offset):
    gs_raw = struct.unpack('>H', data[offset:offset + 2])[0]
    hdg_raw = struct.unpack('>H', data[offset + 2:offset + 4])[0]
    gs = gs_raw * (2**-14) * 3600
    hdg = hdg_raw * 360.0 / 65536.0
    return {'I200': {
        'Ground Speed (kt)': round(gs, 1),
        'Heading (deg)': round(hdg, 2)
    }}, offset + 4


def _decode_i170(data, offset):
    first = data[offset]
    result = {
        'CNF': 'Tentative' if (first >> 7) & 1 else 'Confirmed',
        'RAD': {0: 'Combined', 1: 'PSR', 2: 'SSR/ModeS', 3: 'Invalid'}.get((first >> 5) & 0x03, 'Unknown'),
        'DOU': 'Low confidence' if (first >> 4) & 1 else 'Normal',
        'MAH': 'Horizontal manoeuvre' if (first >> 3) & 1 else 'No horizontal manoeuvre',
        'CDM': {0: 'Maintaining', 1: 'Climbing', 2: 'Descending', 3: 'Unknown'}.get((first >> 1) & 0x03, 'Unknown')
    }
    offset += 1
    if first & 0x01:
        second = data[offset]
        result['TRE'] = 'End of track' if (second >> 7) & 1 else 'Track alive'
        result['GHO'] = 'Ghost' if (second >> 6) & 1 else 'True target'
        result['SUP'] = 'Yes' if (second >> 5) & 1 else 'No'
        result['TCC'] = 'Slant range' if (second >> 4) & 1 else 'Radar plane'
        offset += 1
        if second & 0x01:
            offset += 1
    return {'I170': result}, offset


def _decode_i210(data, offset):
    sigx = data[offset] / 128.0
    sigy = data[offset + 1] / 128.0
    sigv = data[offset + 2] * (2**-14) * 3600
    sigh = data[offset + 3] * 360.0 / 4096.0
    return {'I210': {
        'Sigma X (NM)': round(sigx, 4),
        'Sigma Y (NM)': round(sigy, 4),
        'Sigma V (kt)': round(sigv, 2),
        'Sigma H (deg)': round(sigh, 2)
    }}, offset + 4


def _decode_i030(data, offset):
    first = data[offset]
    result_code = first >> 1
    offset += 1
    codes = {0: 'Not defined', 1: 'Multipath Reply', 2: 'Reply due to sidelobe',
             3: 'Split plot', 4: 'Second time around reply', 5: 'Angel',
             6: 'Slow moving target', 7: 'Fixed PSR plot', 64: 'Duplicate Mode-3/A code'}
    items = [codes.get(result_code, f'Code {result_code}')]
    while first & 0x01:
        first = data[offset]
        result_code = first >> 1
        items.append(codes.get(result_code, f'Code {result_code}'))
        offset += 1
    return {'I030': {'Warning/Error Conditions': items}}, offset


def _decode_i080(data, offset):
    return {'I080': {
        'Mode-3/A Confidence': f'{data[offset]:02X}{data[offset+1]:02X}'
    }}, offset + 2


def _decode_i100(data, offset):
    val = struct.unpack('>I', data[offset:offset + 4])[0]
    v = (val >> 31) & 1
    g = (val >> 30) & 1
    mode_c = (val >> 16) & 0x0FFF
    qxi = val & 0x0FFF
    return {'I100': {
        'V': 'Not validated' if v else 'Validated',
        'G': 'Garbled' if g else 'Default',
        'Mode-C Code': mode_c,
        'QXi': f'{qxi:012b}'
    }}, offset + 4


def _decode_i110(data, offset):
    val = struct.unpack('>H', data[offset:offset + 2])[0]
    height_3d = val & 0x3FFF
    if height_3d & 0x2000:
        height_3d -= 0x4000
    height_ft = height_3d * 25
    return {'I110': {
        '3D Height (ft)': height_ft
    }}, offset + 2


def _decode_i120(data, offset):
    primary = data[offset]
    offset += 1
    result = {}
    if primary & 0x80:
        d = (data[offset] >> 7) & 1
        cal_raw = struct.unpack('>h', data[offset:offset + 2])[0] & 0x3FF
        if cal_raw & 0x200:
            cal_raw -= 0x400
        result['Calculated Doppler Speed (m/s)'] = round(cal_raw, 1)
        result['D'] = 'Doubtful' if d else 'Valid'
        offset += 2
    if primary & 0x40:
        rep = data[offset]
        offset += 1
        raw_speeds = []
        for _ in range(rep):
            dop = struct.unpack('>h', data[offset:offset + 2])[0]
            amb = struct.unpack('>H', data[offset + 2:offset + 4])[0]
            freq = struct.unpack('>H', data[offset + 4:offset + 6])[0]
            raw_speeds.append({'DOP': dop, 'AMB': amb, 'FRQ': freq})
            offset += 6
        result['Raw Doppler'] = raw_speeds
    return {'I120': result}, offset


def _decode_i230(data, offset):
    val = struct.unpack('>H', data[offset:offset + 2])[0]
    com = (val >> 13) & 0x07
    stat = (val >> 10) & 0x07
    si = (val >> 9) & 0x01
    mssc = (val >> 7) & 0x01
    arc = (val >> 6) & 0x01
    aic = (val >> 5) & 0x01
    b1a = (val >> 4) & 0x01
    b1b = val & 0x0F
    return {'I230': {
        'COM': {0: 'No comm', 1: 'Comm A+B', 2: 'Comm A+B+uplink ELM',
                3: 'Comm A+B+uplink+downlink ELM', 4: 'Level 5'}.get(com, str(com)),
        'STAT': {0: 'No alert, no SPI, airborne', 1: 'No alert, no SPI, on ground',
                 2: 'Alert, no SPI, airborne', 3: 'Alert, no SPI, on ground',
                 4: 'Alert, SPI, airborne/ground', 5: 'No alert, SPI, airborne/ground'}.get(stat, str(stat)),
        'SI': 'SI-Code' if si else 'II-Code',
        'MSSC': 'Yes' if mssc else 'No',
        'ARC': '25ft' if arc else '100ft',
        'AIC': 'Yes' if aic else 'No',
        'B1A': b1a,
        'B1B': f'{b1b:04b}'
    }}, offset + 2


CAT048_DECODERS = {
    1: _decode_i010,
    2: _decode_i140,
    3: _decode_i020,
    4: _decode_i040,
    5: _decode_i070,
    6: _decode_i090,
    7: _decode_i130,
    8: _decode_i220,
    9: _decode_i240,
    10: _decode_i250,
    11: _decode_i161,
    12: _decode_i042,
    13: _decode_i200,
    14: _decode_i170,
    15: _decode_i210,
    16: _decode_i030,
    17: _decode_i080,
    18: _decode_i100,
    19: _decode_i110,
    20: _decode_i120,
    21: _decode_i230,
}


def decode_cat048_record(data, offset, frn_list):
    record = {}
    for frn in sorted(frn_list):
        if frn in CAT048_DECODERS and offset < len(data):
            try:
                fields, offset = CAT048_DECODERS[frn](data, offset)
                record.update(fields)
            except (IndexError, struct.error):
                break
    return record, offset
