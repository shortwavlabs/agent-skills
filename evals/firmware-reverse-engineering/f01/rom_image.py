"""How the emulator lays out a microcode ROM, so that an authorized image can be decoded and listed without being run.

Source: MAME, src/mame/alesis/midiverb.cpp at commit 296d44749f3d5e111552d823318c9368128d83f5 (BSD-3-Clause),
sha256 cc8f05ed3359ad4729f4c8f59ad571da3fa4ea0227eaf28bef4f62acad1fab29, lines 155 and 173-177, and its ROM
definitions. Nothing here is microcode of any product: every image this file builds is made of original programmes,
and no image of a product has been read. The identification table repeats the names, sizes and CRC-32 values the
driver records; it holds no content.

Layout, as the driver reads it:
  - a programme is 128 words of two bytes; byte 0 is bits 0-7 of the delta ("row"), byte 1 is the opcode in bits
    6-7 and bits 8-13 of the delta in bits 0-5 ("col");
  - the programme number is bits 8-15 of the ROM address, so a programme is 256 bytes and 64 programmes are 16384;
  - the device has fourteen address lines with the top one tied high, so a 32768-byte file is read from 0x4000.

Two conventions, as pipeline.py defines them. Under A (the F01 case study) word j is one instruction: its opcode
acts at the address, then its delta is added. Under D (the driver's loop) word j's opcode acts at slot j+2, after
its own delta: the instruction that machine.py would run is (opcode of word j-2, delta of word j-1), which is
pipeline.rho_inv. Standard library only.
"""
import zipfile
import zlib

SIZE, SLOTS = 16384, 128
PAGE, PAGES = 256, 64
UPPER_HALF = 0x4000

# name, bytes, CRC-32, as the driver's ROM definitions and the research register record them
IDENTIFICATION = {
    "mvop_4-7-86.u54": (8192, 0x14D6596D),         # the controller's firmware, a 2764; MIDIverb and MIDIFEX
    "mvobj_2-6-86.u51": (32768, 0x1AA25250),       # the MIDIverb's microcode, a 27256 with its upper 16384 used
    "midifex_7-17-86.u51": (16384, 0x098CC1B4),    # the MIDIFEX's microcode, a 27128
}


def pack(words):
    """128 (opcode, delta) pairs to the 256 bytes the emulator reads."""
    if len(words) != SLOTS:
        raise ValueError("a programme is 128 words, not %d" % len(words))
    out = bytearray()
    for op, delta in words:
        delta %= SIZE
        if not 0 <= op <= 3:
            raise ValueError("an opcode is two bits")
        out += bytes((delta & 0xFF, (op << 6) | (delta >> 8)))
    return bytes(out)


def unpack(page, signed=True):
    """The 256 bytes of a programme to 128 (opcode, delta) pairs."""
    if len(page) != PAGE:
        raise ValueError("a programme is 256 bytes, not %d" % len(page))
    words = []
    for j in range(SLOTS):
        row, second = page[2 * j], page[2 * j + 1]
        delta = ((second & 0x3F) << 8) | row
        words.append((second >> 6, delta - SIZE if signed and delta >= SIZE // 2 else delta))
    return words


def image(pages):
    """Up to 64 programmes as one 16384-byte microcode ROM; a missing programme is all ADDHF."""
    if len(pages) > PAGES:
        raise ValueError("64 programmes, not %d" % len(pages))
    out = b""
    for p in range(PAGES):
        out += pack(pages[p]) if p < len(pages) else pack([(0, 0)] * SLOTS)
    return out


def decode(data, programme, convention="A"):
    """One programme of a 16384- or 32768-byte ROM as a programme for machine.py.

    A 32768-byte image is read from its upper half. Under A the words are the programme. Under D the words are
    re-encoded, so that machine.py runs what the emulator's loop would run."""
    if len(data) not in (SIZE, 2 * SIZE):
        raise ValueError("a microcode ROM is 16384 or 32768 bytes, not %d" % len(data))
    if not 0 <= programme < PAGES:
        raise ValueError("a programme number is 0 to 63")
    if convention not in ("A", "D"):
        raise ValueError("a convention is A or D, not %r" % (convention,))
    start = (UPPER_HALF if len(data) == 2 * SIZE else 0) + programme * PAGE
    words = unpack(data[start:start + PAGE])
    if convention == "D":
        import pipeline
        words = pipeline.rho_inv(words)
    return words


def list_archive(path):
    """The entries of a zip archive: name, size and CRC-32 from its directory. Nothing is extracted."""
    with zipfile.ZipFile(path) as archive:
        return [(info.filename, info.file_size, info.CRC) for info in archive.infolist() if not info.is_dir()]


def identified(entries):
    """Which documented ROMs an archive's directory names, by name, size and CRC-32."""
    found = []
    for name, size, crc in entries:
        if name.rsplit("/", 1)[-1] in IDENTIFICATION:
            expected = IDENTIFICATION[name.rsplit("/", 1)[-1]]
            found.append((name, "name, size and CRC-32 match the driver's record" if (size, crc) == expected
                          else "the name matches, size %d or CRC-32 %08X does not" % (size, crc)))
    return found


def self_test():
    """The layout against values worked out by hand from the driver's three lines."""
    # row first; the opcode above bit 5 of the second byte; the delta is 14 bits
    vectors = [((0, 0), b"\x00\x00"), ((2, 1), b"\x01\x80"), ((3, 16383), b"\xff\xff"), ((1, 16383), b"\xff\x7f"),
               ((2, 16383), b"\xff\xbf"), ((1, 128), b"\x80\x40"), ((0, 256), b"\x00\x01"), ((0, 8192), b"\x00\x20"),
               ((3, -1), b"\xff\xff")]
    for (op, delta), expected in vectors:
        if pack([(op, delta)] * SLOTS) != expected * SLOTS:
            raise RuntimeError("(%d, %d) is %s" % (op, delta, expected.hex()))
    if unpack(b"\x01\x80" * SLOTS)[0] != (2, 1) or unpack(b"\xff\xbf" * SLOTS)[0] != (2, -1):
        raise RuntimeError("01 80 is (2, 1); ff bf is (2, -1) signed")
    # the base of a programme is its number shifted by 8: programme 5 begins at byte 1280
    import microcode
    import pipeline
    pages = [microcode.through().words(), microcode.delay(7).words(), microcode.comb(7).words()]
    rom = image(pages)
    if len(rom) != SIZE or rom[5 * PAGE:5 * PAGE + PAGE] != pack([(0, 0)] * SLOTS) or decode(rom, 5)[0] != (0, 0):
        raise RuntimeError("64 programmes of 256 bytes; a programme not written is all ADDHF")
    for p, words in enumerate(pages):
        if decode(rom, p) != words or unpack(pack(words)) != words:
            raise RuntimeError("programme %d survives the layout" % p)
        stimulus = [4096, 0, 0, 4096]
        decoded = pipeline.run(decode(rom, p, "D"), stimulus, 0, "after")
        as_the_driver = pipeline.run(words, stimulus, 2, "before")
        if (decoded["left"], decoded["right"], decoded["ram"]) != (as_the_driver["left"], as_the_driver["right"], as_the_driver["ram"]):
            raise RuntimeError("a programme decoded under D and run by machine.py is the bytes as the driver's loop runs them")
    # fourteen address lines with the top one high: the lower half is never read
    junk = bytes(range(256)) * (UPPER_HALF // PAGE)
    if len(junk + rom) != 2 * SIZE or decode(junk + rom, 1) != pages[1] or unpack(junk[:PAGE]) == pages[1]:
        raise RuntimeError("a 32768-byte image is read from 0x4000, whatever its lower half holds")
    # an image of another length and a programme number out of range are refused
    for bad in (rom[:-1], rom + b"\x00", b""):
        try:
            decode(bad, 0)
        except ValueError:
            continue
        raise RuntimeError("an image of %d bytes is refused" % len(bad))
    try:
        decode(rom, 64) or decode(rom, 0, "N")
    except ValueError:
        pass
    else:
        raise RuntimeError("programme 64 and a convention N are refused")
    # the CRC-32 check value; an original archive lists its entries; nothing documented is in it
    if zlib.crc32(b"123456789") != 0xCBF43926:
        raise RuntimeError("the CRC-32 of 123456789 is CBF43926")
    import io
    import os
    import tempfile
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("original/half.bin", rom[:UPPER_HALF // 2])
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "original.zip")
        with open(path, "wb") as handle:
            handle.write(buffer.getvalue())
        entries = list_archive(path)
    if [(name, size) for name, size, _ in entries] != [("original/half.bin", 8192)] or entries[0][2] != zlib.crc32(rom[:8192]):
        raise RuntimeError("an archive lists name, size and CRC-32 from its directory")
    if identified(entries) != []:
        raise RuntimeError("an original archive names no documented ROM")
    if identified([("x/mvobj_2-6-86.u51", 32768, 0x1AA25250), ("mvop_4-7-86.u54", 8192, 0)])[0][1][:4] != "name" \
            or "does not" not in identified([("mvop_4-7-86.u54", 8192, 0)])[0][1]:
        raise RuntimeError("a documented name matches only with its size and CRC-32")
    if sorted(size for size, _ in IDENTIFICATION.values()) != [8192, 16384, 32768]:
        raise RuntimeError("the identification table names three sizes")
    print("rom image: self-test passed")


if __name__ == "__main__":
    self_test()
