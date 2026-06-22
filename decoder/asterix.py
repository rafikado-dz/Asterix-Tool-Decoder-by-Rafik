import struct
from .cat034 import decode_cat034_record
from .cat048 import decode_cat048_record


def parse_fspec(data, offset):
    fspec_bytes = []
    while offset < len(data):
        byte = data[offset]
        fspec_bytes.append(byte)
        offset += 1
        if not (byte & 0x01):
            break
    frn_list = []
    for i, b in enumerate(fspec_bytes):
        for bit in range(7):
            if b & (0x80 >> bit):
                frn_list.append(i * 7 + bit + 1)
    return frn_list, offset


def parse_asterix_file(filepath):
    with open(filepath, 'rb') as f:
        data = f.read()
    return parse_asterix_data(data)


def parse_asterix_data(data):
    records = []
    offset = 0
    while offset < len(data) - 2:
        cat = data[offset]
        length = struct.unpack('>H', data[offset + 1:offset + 3])[0]
        if length < 3 or offset + length > len(data):
            break
        block_data = data[offset + 3:offset + length]
        block_offset = 0
        while block_offset < len(block_data):
            frn_list, new_offset = parse_fspec(block_data, block_offset)
            record_start = new_offset
            if cat == 48:
                record, new_offset = decode_cat048_record(block_data, new_offset, frn_list)
            elif cat == 34:
                record, new_offset = decode_cat034_record(block_data, new_offset, frn_list)
            else:
                break
            record['category'] = cat
            record['frn_list'] = frn_list
            records.append(record)
            block_offset = new_offset
            if new_offset <= record_start:
                break
        offset += length
    return records
