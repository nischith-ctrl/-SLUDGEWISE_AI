"""
SLUDGEWISE AI – Digital Form 10 QR Code & HOWM Rule 19 7-Copy Statutory Manifest Engine
=======================================================================================
Generates genuine ISO/IEC 18004 scannable SVG QR codes (Byte-mode + GF(256) Reed-Solomon
error correction, Level L, Versions 2–6) with zero external dependencies, alongside the
official CPCB Hazardous and Other Wastes (Management & Transboundary Movement) Rules 2016
Rule 19(1) 7-Copy Color-Coded Manifest Chain.
"""

import html

# ---------------- GF(256) Arithmetic (Primitive Polynomial 0x11D) ----------------
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(nsym: int):
    g = [1]
    for i in range(nsym):
        nxt = [0] * (len(g) + 1)
        factor = _GF_EXP[i]
        for j, val in enumerate(g):
            nxt[j] ^= val
            nxt[j + 1] ^= _gf_mul(val, factor)
        g = nxt
    return g


def _rs_encode(data_bytes, nsym: int):
    gen = _rs_generator_poly(nsym)
    res = list(data_bytes) + [0] * nsym
    for i in range(len(data_bytes)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data_bytes):]


# QR Level-L Single-Block / 2-Block Specs: version -> (size, data_codewords, ec_per_block, num_blocks, align_centers)
_QR_SPECS = {
    2: (25, 34, 10, 1, [6, 18]),
    3: (29, 55, 15, 1, [6, 22]),
    4: (33, 80, 20, 1, [6, 26]),
    5: (37, 108, 26, 1, [6, 30]),
    6: (41, 136, 18, 2, [6, 34]),
}

# Precomputed BCH(15,5) format bits for Level L (01) and Mask 0 (000) -> 01000
_FORMAT_BITS_L_MASK0 = 0b111011111000100


def generate_qr_svg(payload_text: str, box_size: int = 4, border: int = 3) -> str:
    """
    Encodes `payload_text` (up to 134 UTF-8 bytes) into a standard ISO/IEC 18004
    QR code SVG string scannable by any smartphone camera.
    """
    raw = payload_text.encode('utf-8')[:132]
    n = len(raw)

    ver = 6
    for v, spec in _QR_SPECS.items():
        if n + 2 <= spec[1]:
            ver = v
            break

    size, total_data_cw, ec_per_block, num_blocks, align_pos = _QR_SPECS[ver]

    # Build bit stream: Byte mode (0100) + 8-bit length + payload + terminator
    bits = [0, 1, 0, 0]
    for shift in range(7, -1, -1):
        bits.append((n >> shift) & 1)
    for b in raw:
        for shift in range(7, -1, -1):
            bits.append((b >> shift) & 1)

    max_bits = total_data_cw * 8
    term = min(4, max_bits - len(bits))
    bits.extend([0] * term)
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords = []
    for i in range(0, len(bits), 8):
        val = 0
        for bit in bits[i:i + 8]:
            val = (val << 1) | bit
        codewords.append(val)

    pad_bytes = [0xEC, 0x11]
    p_idx = 0
    while len(codewords) < total_data_cw:
        codewords.append(pad_bytes[p_idx % 2])
        p_idx += 1

    # Split blocks & compute Reed-Solomon EC
    block_len = total_data_cw // num_blocks
    data_blocks = [codewords[i * block_len:(i + 1) * block_len] for i in range(num_blocks)]
    ec_blocks = [_rs_encode(blk, ec_per_block) for blk in data_blocks]

    interleaved = []
    for col in range(block_len):
        for b in range(num_blocks):
            interleaved.append(data_blocks[b][col])
    for col in range(ec_per_block):
        for b in range(num_blocks):
            interleaved.append(ec_blocks[b][col])

    final_bits = []
    for cw in interleaved:
        for shift in range(7, -1, -1):
            final_bits.append((cw >> shift) & 1)
    final_bits.extend([0] * 7)  # Remainder bits

    # Initialize grid
    grid = [[None for _ in range(size)] for _ in range(size)]
    is_func = [[False for _ in range(size)] for _ in range(size)]

    def set_func(r, c, val):
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = 1 if val else 0
            is_func[r][c] = True

    def place_finder(top, left):
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr, cc = top + r, left + c
                if 0 <= rr < size and 0 <= cc < size:
                    in_outer = (0 <= r <= 6 and 0 <= c <= 6)
                    in_white = (1 <= r <= 5 and 1 <= c <= 5)
                    in_core = (2 <= r <= 4 and 2 <= c <= 4)
                    val = 1 if (in_outer and (not in_white or in_core)) else 0
                    set_func(rr, cc, val)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Alignment patterns
    for ar in align_pos:
        for ac in align_pos:
            if (ar == 6 and ac == 6) or (ar == 6 and ac == size - 7) or (ar == size - 7 and ac == 6):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dist = max(abs(dr), abs(dc))
                    set_func(ar + dr, ac + dc, dist != 1)

    # Timing patterns
    for i in range(8, size - 8):
        set_func(6, i, i % 2 == 0)
        set_func(i, 6, i % 2 == 0)

    # Dark module + reserve format areas
    set_func(size - 8, 8, True)
    for i in range(9):
        if not is_func[8][i]:
            set_func(8, i, False)
        if not is_func[i][8]:
            set_func(i, 8, False)
    for i in range(8):
        if not is_func[8][size - 1 - i]:
            set_func(8, size - 1 - i, False)
        if not is_func[size - 1 - i][8]:
            set_func(size - 1 - i, 8, False)

    # Zig-zag data placement with Mask 0 ((r + c) % 2 == 0)
    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not is_func[r][c]:
                    b = final_bits[bit_idx] if bit_idx < len(final_bits) else 0
                    bit_idx += 1
                    if (r + c) % 2 == 0:
                        b ^= 1
                    grid[r][c] = b
        upward = not upward
        col -= 2

    # Write Format Bits (Level L, Mask 0)
    fmt = _FORMAT_BITS_L_MASK0
    # Around top-left
    tl_coords = [
        (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
        (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)
    ]
    for idx, (r, c) in enumerate(tl_coords):
        bit = (fmt >> (14 - idx)) & 1
        grid[r][c] = bit

    # Split across bottom-left and top-right
    for idx in range(7):
        bit = (fmt >> (14 - idx)) & 1
        grid[size - 1 - idx][8] = bit
    for idx in range(7, 15):
        bit = (fmt >> (14 - idx)) & 1
        grid[8][size - 15 + idx] = bit

    total_px = (size + border * 2) * box_size
    rects = []
    for r in range(size):
        for c in range(size):
            if grid[r][c]:
                x = (c + border) * box_size
                y = (r + border) * box_size
                rects.append(f'<rect x="{x}" y="{y}" width="{box_size}" height="{box_size}"/>')

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_px} {total_px}" '
        f'width="{total_px}" height="{total_px}" shape-rendering="crispEdges" role="img" '
        f'aria-label="CPCB Form 10 QR Code">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>'
        f'<g fill="#0f172a">{"".join(rects)}</g>'
        f'</svg>'
    )


HOWM_FORM10_SEVEN_COPIES = [
    {
        'copy_no': 1,
        'color_name': 'White',
        'hex_bg': '#f8fafc',
        'hex_border': '#94a3b8',
        'hex_text': '#0f172a',
        'holder': 'Sender → SPCB',
        'purpose': 'Forwarded by Generator (Occupier) to State Pollution Control Board upon dispatch',
        'unlock_states': ['Dispatched', 'In Transit', 'Delivered']
    },
    {
        'copy_no': 2,
        'color_name': 'Yellow',
        'hex_bg': '#fef9c3',
        'hex_border': '#eab308',
        'hex_text': '#713f12',
        'holder': 'Sender Retained',
        'purpose': 'Signed by Transporter at Factory Gate & retained by Occupier for Form 3 register',
        'unlock_states': ['Prepared', 'Scheduled', 'Dispatched', 'In Transit', 'Delivered']
    },
    {
        'copy_no': 3,
        'color_name': 'Pink',
        'hex_bg': '#fce7f3',
        'hex_border': '#ec4899',
        'hex_text': '#831843',
        'holder': 'Receiver Retained',
        'purpose': 'Retained by TSDF / Cement Kiln AFR Operator upon weighbridge acceptance',
        'unlock_states': ['Delivered']
    },
    {
        'copy_no': 4,
        'color_name': 'Orange',
        'hex_bg': '#ffedd5',
        'hex_border': '#f97316',
        'hex_text': '#7c2d12',
        'holder': 'Transporter Copy',
        'purpose': 'Returned to Hazardous Waste Carrier after Receiver sign-off at destination gate',
        'unlock_states': ['In Transit', 'Delivered']
    },
    {
        'copy_no': 5,
        'color_name': 'Green',
        'hex_bg': '#dcfce7',
        'hex_border': '#22c55e',
        'hex_text': '#14532d',
        'holder': 'Receiver → SPCB',
        'purpose': 'Sent by TSDF / Co-processor to SPCB after final incineration, landfill, or AFR destruction',
        'unlock_states': ['Delivered_Confirmed']
    },
    {
        'copy_no': 6,
        'color_name': 'Blue',
        'hex_bg': '#dbeafe',
        'hex_border': '#3b82f6',
        'hex_text': '#1e3a8a',
        'holder': 'Receiver → Sender',
        'purpose': 'Final closed-loop destruction certificate returned to Generator within 30 days',
        'unlock_states': ['Delivered_Confirmed']
    },
    {
        'copy_no': 7,
        'color_name': 'Red',
        'hex_bg': '#fee2e2',
        'hex_border': '#ef4444',
        'hex_text': '#7f1d1d',
        'holder': 'Inter-State SPCB',
        'purpose': 'Sent to Sender State SPCB only when consignment crosses state borders (Rule 19(2))',
        'unlock_states': ['Delivered_Confirmed']
    }
]


def build_form10_digital_pass(transport) -> dict:
    """
    Constructs the scannable QR payload and 7-Copy HOWM Rule 19 status chain
    for a TransportRecord ORM object.
    """
    batch_code = transport.batch.batch_code if transport.batch else f"BATCH-{transport.batch_id}"
    haz_cls = "HAZ" if (transport.batch and "Hazardous" in (transport.batch.hazardous_class or "")) else "NONHAZ"
    payload = (
        f"CPCB-F10|{transport.tracking_number}|B:{batch_code}|"
        f"KG:{transport.transport_quantity_kg:.0f}|VEH:{transport.vehicle_registration}|"
        f"CLS:{haz_cls}|ST:{transport.current_status}"
    )
    qr_svg = generate_qr_svg(payload, box_size=4, border=2)

    has_disposal = bool(getattr(transport, 'disposal_record', None))
    eff_state = 'Delivered_Confirmed' if (transport.current_status == 'Delivered' and has_disposal) else transport.current_status

    copies = []
    for c in HOWM_FORM10_SEVEN_COPIES:
        done = (eff_state in c['unlock_states']) or (eff_state == 'Delivered_Confirmed' and c['copy_no'] <= 6)
        if c['copy_no'] == 7:
            # Check if vehicle state code differs from destination state hint
            veh_prefix = (transport.vehicle_registration or '')[:2].upper()
            inter_state = bool(veh_prefix and veh_prefix not in (transport.destination_facility or '').upper()[:15] and eff_state == 'Delivered_Confirmed')
            state_label = 'Filed (Inter-State)' if inter_state else 'N/A (Intra-State)'
            done = inter_state
        else:
            state_label = 'Signed & Logged' if done else 'Pending Custody Step'

        copies.append({
            **c,
            'is_complete': done,
            'status_label': state_label
        })

    return {
        'qr_payload': html.escape(payload),
        'qr_svg': qr_svg,
        'seven_copies': copies,
        'completed_copies': sum(1 for item in copies[:6] if item['is_complete'])
    }
