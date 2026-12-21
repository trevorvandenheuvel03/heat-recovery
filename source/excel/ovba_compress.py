"""MS-OVBA 2.4.1 compression (RLE/LZ77 variant used for VBA source and the dir stream)."""
import struct


def _bitcount(difference):
    bc = 4
    while (1 << bc) < difference:
        bc += 1
    return bc


def _compress_chunk(data):
    """Compress up to 4096 bytes; returns the CompressedChunk bytes (header + data)."""
    out = bytearray()
    pos, n = 0, len(data)
    while pos < n:
        flag_index = len(out)
        out.append(0)
        flag = 0
        for bit in range(8):
            if pos >= n:
                break
            difference = pos
            best_len, best_off = 0, 0
            if difference > 0:
                bc = _bitcount(difference)
                max_len = (0xFFFF >> bc) + 3
                limit = min(max_len, n - pos)
                if limit >= 3:
                    # search backwards for the longest match (matches may overlap the current position)
                    for cand in range(pos - 1, -1, -1):
                        if data[cand] != data[pos]:
                            continue
                        ln = 0
                        while ln < limit and data[cand + ln] == data[pos + ln]:
                            ln += 1
                        if ln > best_len:
                            best_len, best_off = ln, pos - cand
                            if ln == limit:
                                break
            if best_len >= 3:
                bc = _bitcount(difference)
                token = ((best_off - 1) << (16 - bc)) | (best_len - 3)
                out += struct.pack("<H", token)
                flag |= 1 << bit
                pos += best_len
            else:
                out.append(data[pos])
                pos += 1
        out[flag_index] = flag
    if len(out) > 4096:
        # store uncompressed (only valid for a full 4096-byte chunk)
        assert len(data) == 4096
        return struct.pack("<H", 0x3FFF) + bytes(data)
    header = (len(out) + 2 - 3) | (0b011 << 12) | (1 << 15)
    return struct.pack("<H", header) + bytes(out)


def compress(data):
    data = bytes(data)
    out = bytearray(b"\x01")
    for i in range(0, len(data), 4096):
        out += _compress_chunk(data[i:i + 4096])
    return bytes(out)
