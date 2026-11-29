"""Minimal Ultra HDR (gain map JPEG) writer.

An Ultra HDR file is an ordinary JPEG (the SDR photo everyone sees) followed by a small
grayscale JPEG, the gain map, that tells HDR screens how much brighter each area may glow.
Readers find the gain map through an MPF index, Adobe/Google `hdrgm` XMP (Ultra HDR v1)
and ISO 21496-1 metadata. The SDR bytes are kept exactly as given, so nothing changes on
ordinary screens.

    attach(sdr_jpeg_bytes, gain_map_L_image, cap_stops) -> bytes
where the gain map stores log2(HDR / SDR) scaled so 0 = no boost and 255 = cap_stops.
"""
import io
import struct

OFFSET = 1 / 64            # sdr/hdr black offsets used when the gain map was made
XMP_NS = b'http://ns.adobe.com/xap/1.0/\x00'
ISO_NS = b'urn:iso:std:iso:ts:21496:-1\x00'


def _seg(marker, payload):
    return b'\xff' + bytes([marker]) + struct.pack('>H', len(payload) + 2) + payload


def _xmp(body):
    return _seg(0xE1, XMP_NS + (
        '<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="Adobe XMP Core 5.1.2">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">' + body +
        '</rdf:RDF></x:xmpmeta>').encode())


def _frac(v, d=1_000_000):
    return round(v * d), d


def _iso_full(cap):
    """ISO 21496-1 gain map metadata, one channel, explicit numerator/denominator pairs."""
    out = struct.pack('>HHB', 0, 0, 0x40)           # min version, writer version, flags: use base colour space
    out += struct.pack('>IIII', 0, 1, *_frac(cap))   # base headroom 0 stops, alternate headroom = cap
    gmin, gmax = (0, 1), _frac(cap)
    out += struct.pack('>iIiIIIiIiI', *gmin, *gmax, 1, 1, *_frac(OFFSET), *_frac(OFFSET))
    return out


def _skip_app0(jpg):
    """Position just after SOI (and a leading JFIF APP0 if there is one)."""
    assert jpg[:2] == b'\xff\xd8', 'not a JPEG'
    i = 2
    if jpg[i:i + 2] == b'\xff\xe0':
        i += 2 + struct.unpack('>H', jpg[i + 2:i + 4])[0]
    return i


def attach(sdr, gain_map, cap):
    cap = float(cap)
    # 1. the gain map image, with its own XMP + ISO metadata
    b = io.BytesIO(); gain_map.convert('L').save(b, 'JPEG', quality=90, optimize=True); gm = b.getvalue()
    gm_xmp = _xmp(
        '<rdf:Description rdf:about="" xmlns:hdrgm="http://ns.adobe.com/hdr-gain-map/1.0/" '
        f'hdrgm:Version="1.0" hdrgm:GainMapMin="0" hdrgm:GainMapMax="{cap:.6f}" hdrgm:Gamma="1" '
        f'hdrgm:OffsetSDR="{OFFSET:.6f}" hdrgm:OffsetHDR="{OFFSET:.6f}" '
        f'hdrgm:HDRCapacityMin="0" hdrgm:HDRCapacityMax="{cap:.6f}" hdrgm:BaseRenditionIsHDR="False"/>')
    gm = gm[:2] + gm_xmp + _seg(0xE2, ISO_NS + _iso_full(cap)) + gm[2:]

    # 2. the primary image: SDR bytes untouched, plus XMP directory, ISO version box and MPF index
    def primary(mpf):
        xmp = _xmp(
            '<rdf:Description rdf:about="" xmlns:Container="http://ns.google.com/photos/1.0/container/" '
            'xmlns:Item="http://ns.google.com/photos/1.0/container/item/" '
            'xmlns:hdrgm="http://ns.adobe.com/hdr-gain-map/1.0/" hdrgm:Version="1.0">'
            '<Container:Directory><rdf:Seq>'
            '<rdf:li rdf:parseType="Resource"><Container:Item Item:Semantic="Primary" Item:Mime="image/jpeg"/></rdf:li>'
            f'<rdf:li rdf:parseType="Resource"><Container:Item Item:Semantic="GainMap" Item:Mime="image/jpeg" Item:Length="{len(gm)}"/></rdf:li>'
            '</rdf:Seq></Container:Directory></rdf:Description>')
        i = _skip_app0(sdr)
        head = sdr[:i] + xmp + _seg(0xE2, ISO_NS + struct.pack('>HH', 0, 0))
        mpf_at = len(head) + 4 + 4  # FF E2, length, then "MPF\0" -> TIFF header starts here
        return head + mpf + sdr[i:], mpf_at

    def mpf(primary_len, gm_offset):
        # TIFF header (big endian) + one IFD with version, image count and the MP entry table
        ifd_start = 8
        entries = 3
        table_at = ifd_start + 2 + entries * 12 + 4
        ifd = struct.pack('>H', entries)
        ifd += struct.pack('>HHI4s', 0xB000, 7, 4, b'0100')
        ifd += struct.pack('>HHII', 0xB001, 4, 1, 2)
        ifd += struct.pack('>HHII', 0xB002, 7, 32, table_at)
        ifd += struct.pack('>I', 0)
        table = struct.pack('>IIIHH', 0x030000, primary_len, 0, 0, 0)
        table += struct.pack('>IIIHH', 0x000000, len(gm), gm_offset, 0, 0)
        return _seg(0xE2, b'MPF\x00' + b'MM\x00\x2a' + struct.pack('>I', ifd_start) + ifd + table)

    # the MPF block has a fixed size, so build once to learn the layout, then fill in the numbers.
    # MPF offsets count from the start of its own TIFF header.
    p0, mpf_at = primary(mpf(0, 0))
    p, _ = primary(mpf(len(p0), len(p0) - mpf_at))
    assert len(p) == len(p0)
    return p + gm
