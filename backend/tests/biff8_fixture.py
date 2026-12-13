"""Pure-Python generator for genuine BIFF8 OLE2 binary .xls test fixtures."""

import struct
from typing import List, Sequence, Tuple, Union

CellValue = Union[str, int, float, None]


def _biff_record(rec_type: int, payload: bytes) -> bytes:
    return struct.pack("<HH", rec_type, len(payload)) + payload


def _bof_record(substream_type: int) -> bytes:
    # BIFF8 BOF (version 0x0600, substream_type 0x0005=globals or 0x0010=sheet)
    payload = struct.pack("<HHHHII", 0x0600, substream_type, 0, 0, 0, 0)
    return _biff_record(0x0809, payload)


def _boundsheet_placeholder(name: str) -> bytes:
    encoded = name.encode("latin-1")
    # offset(4), grbit(2), cch(1), unicode_flag(1), chars
    payload = struct.pack("<IHBB", 0, 0x0000, len(encoded), 0) + encoded
    return _biff_record(0x0085, payload)


def _label_record(row: int, col: int, text: str) -> bytes:
    # BIFF8 LABEL (0x0204): row, col, xf=0, cch(2), flags=0x01(UTF-16LE), utf16 bytes
    encoded = text.encode("utf-16-le")
    cch = len(text)
    payload = struct.pack("<HHHHB", row, col, 0, cch, 0x01) + encoded
    return _biff_record(0x0204, payload)


def _number_record(row: int, col: int, value: float) -> bytes:
    payload = struct.pack("<HHHd", row, col, 0, float(value))
    return _biff_record(0x0203, payload)


def _build_sheet_stream(rows: Sequence[Sequence[CellValue]]) -> bytes:
    parts = [_bof_record(0x0010)]
    max_row = len(rows)
    max_col = max((len(r) for r in rows), default=0)
    parts.append(
        _biff_record(
            0x0200,
            struct.pack("<IIHHH", 0, max_row, 0, max_col, 0),
        )
    )
    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            if val is None or val == "":
                continue
            if isinstance(val, str):
                parts.append(_label_record(r_idx, c_idx, val))
            elif isinstance(val, (int, float)):
                parts.append(_number_record(r_idx, c_idx, float(val)))
    parts.append(_biff_record(0x000A, b""))
    return b"".join(parts)


def _pack_ole2_compound(workbook_stream: bytes) -> bytes:
    """Wrap a BIFF8 Workbook stream (>=4096 bytes) inside a valid OLE2 container."""
    sector_size = 512
    # Pad stream to >= 4096 bytes (regular FAT) and multiple of 512
    padded_len = max(4096, ((len(workbook_stream) + sector_size - 1) // sector_size) * sector_size)
    stream_padded = workbook_stream.ljust(padded_len, b"\x00")
    num_stream_sectors = len(stream_padded) // sector_size

    # Layout:
    # Sector 0: FAT
    # Sector 1: Directory
    # Sector 2..(2 + num_stream_sectors - 1): Workbook stream
    fat_sector_id = 0
    dir_sector_id = 1
    stream_start_sector = 2

    fat_entries = [0xFFFFFFFF] * (sector_size // 4)
    fat_entries[fat_sector_id] = 0xFFFFFFFD  # FATSECT
    fat_entries[dir_sector_id] = 0xFFFFFFFE  # ENDOFCHAIN
    for i in range(num_stream_sectors):
        sec_idx = stream_start_sector + i
        fat_entries[sec_idx] = (
            sec_idx + 1 if i < num_stream_sectors - 1 else 0xFFFFFFFE
        )
    fat_sector = struct.pack("<" + "I" * (sector_size // 4), *fat_entries)

    def dir_entry(
        name: str,
        obj_type: int,
        color: int,
        left_sib: int,
        right_sib: int,
        child: int,
        start_sec: int,
        size: int,
    ) -> bytes:
        raw_name = (name + "\x00").encode("utf-16-le") if name else b""
        name_len = len(raw_name)
        name_field = raw_name.ljust(64, b"\x00")
        return (
            name_field
            + struct.pack("<HBB", name_len, obj_type, color)
            + struct.pack("<III", left_sib, right_sib, child)
            + b"\x00" * 16  # CLSID
            + struct.pack("<I", 0)  # State bits
            + b"\x00" * 16  # Creation/Modified timestamps
            + struct.pack("<III", start_sec, size, 0)
        )

    no_stream = 0xFFFFFFFF
    root_entry = dir_entry("Root Entry", 5, 1, no_stream, no_stream, 1, 0xFFFFFFFE, 0)
    wb_entry = dir_entry(
        "Workbook",
        2,
        1,
        no_stream,
        no_stream,
        no_stream,
        stream_start_sector,
        len(stream_padded),
    )
    unused_entry = dir_entry("", 0, 0, no_stream, no_stream, no_stream, 0, 0)
    dir_sector = root_entry + wb_entry + unused_entry + unused_entry

    # 512-byte OLE2 Header
    difat = [fat_sector_id] + [0xFFFFFFFF] * 108
    header = (
        b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"
        + b"\x00" * 16  # CLSID
        + struct.pack("<HH", 0x003E, 0x0003)  # minor/major version
        + struct.pack("<HH", 0xFFFE, 0x0009)  # byte order, sector shift (512)
        + struct.pack("<H", 6)
        + b"\x00" * 6  # mini sector shift, reserved (6 bytes)
        + struct.pack("<II", 0, 1)  # dir sectors (0 for v3), FAT sectors (1)
        + struct.pack("<II", dir_sector_id, 0)  # first dir sector, tx signature
        + struct.pack("<II", 4096, 0xFFFFFFFE)  # mini cutoff, first minifat
        + struct.pack("<III", 0, 0xFFFFFFFE, 0)  # num minifat, first difat, num difat
        + struct.pack("<" + "I" * 109, *difat)
    )
    assert len(header) == 512
    assert len(fat_sector) == 512
    assert len(dir_sector) == 512

    return header + fat_sector + dir_sector + stream_padded


def build_biff8_xls_bytes(sheets: List[Tuple[str, Sequence[Sequence[CellValue]]]]) -> bytes:
    """Create a genuine binary BIFF8 .xls workbook readable by xlrd and Excel."""
    globals_prefix = [
        _bof_record(0x0005),
        _biff_record(0x0042, struct.pack("<H", 1200)),  # CODEPAGE UTF-16
        _biff_record(0x003D, struct.pack("<HHHHHBBBB", 0, 0, 10000, 6000, 0x0038, 0, 0, 0, 0) + b"\x00" * 5),  # WINDOW1
        _biff_record(0x00E0, b"\x00" * 20),  # Minimal XF
    ]
    prefix_bytes = b"".join(globals_prefix)

    boundsheet_records = [_boundsheet_placeholder(name) for name, _rows in sheets]
    globals_eof = _biff_record(0x000A, b"")

    globals_total_len = (
        len(prefix_bytes) + sum(len(r) for r in boundsheet_records) + len(globals_eof)
    )

    sheet_streams: List[bytes] = []
    sheet_offsets: List[int] = []
    running_offset = globals_total_len
    for _name, rows in sheets:
        sheet_offsets.append(running_offset)
        stream = _build_sheet_stream(rows)
        sheet_streams.append(stream)
        running_offset += len(stream)

    # Rewrite BOUNDSHEET records with real byte offsets
    final_boundsheets: List[bytes] = []
    for (name, _rows), offset in zip(sheets, sheet_offsets):
        encoded = name.encode("latin-1")
        payload = struct.pack("<IHBB", offset, 0x0000, len(encoded), 0) + encoded
        final_boundsheets.append(_biff_record(0x0085, payload))

    workbook_stream = (
        prefix_bytes + b"".join(final_boundsheets) + globals_eof + b"".join(sheet_streams)
    )
    return _pack_ole2_compound(workbook_stream)
