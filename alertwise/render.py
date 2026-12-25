"""Small, dependency-free 2D structure drawing on top of RDKit coordinates.

RDKit computes the 2D layout and the stereochemistry wedges. This module turns
that layout into SVG so the app does not need RDKit's compiled drawing backend,
which depends on desktop libraries (X11, cairo) that many servers do not have.
"""

from __future__ import annotations

from html import escape

from rdkit import Chem
from rdkit.Chem import rdDepictor

VIEW_W = 720
VIEW_H = 480

ATOM_COLORS = {
    "N": "#2E5BDB",
    "O": "#D2463E",
    "S": "#A56B0A",
    "P": "#C4621F",
    "F": "#1F8A66",
    "Cl": "#1F8A66",
    "Br": "#9A4A22",
    "I": "#7A3E9D",
    "B": "#B05A7A",
    "Si": "#6B7280",
    "Se": "#A56B0A",
    "As": "#7A3E9D",
    "Hg": "#6B7280",
    "Fe": "#B4532A",
    "Zn": "#6B7280",
    "Cu": "#B4532A",
    "Gd": "#6B7280",
    "Lu": "#6B7280",
    "Ga": "#6B7280",
    "In": "#6B7280",
    "Tl": "#6B7280",
    "Bi": "#6B7280",
    "Al": "#6B7280",
    "Li": "#B4532A",
    "Na": "#B4532A",
    "K": "#B4532A",
    "Ca": "#B4532A",
    "Mg": "#B4532A",
    "Ra": "#6B7280",
    "Tc": "#6B7280",
    "Pt": "#6B7280",
}

INK = "#1E2C26"
LABEL_BG = "#FFFDF8"
HALO_OPACITY = 0.34
HALOGENS = {"F", "Cl", "Br", "I"}


def atom_color(symbol: str) -> str:
    return ATOM_COLORS.get(symbol, INK)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _atom_label(atom) -> tuple[str, int, int] | None:
    """Return (text, charge, isotope) for an atom that needs a text label."""
    symbol = atom.GetSymbol()
    charge = atom.GetFormalCharge()
    isotope = atom.GetIsotope()
    if symbol == "C" and charge == 0 and isotope == 0:
        return None

    hs = atom.GetTotalNumHs()
    label = symbol
    if symbol not in HALOGENS and symbol != "C" and hs > 0:
        label += "H" if hs == 1 else f"H{hs}"
    if symbol == "C":
        if hs > 0:
            label += "H" if hs == 1 else f"H{hs}"
    if isotope:
        label = f"{isotope}{label}"
    return label, charge, isotope


def _charge_text(charge: int) -> str:
    sign = "+" if charge > 0 else "\u2212"
    n = abs(charge)
    return sign if n == 1 else f"{n}{sign}"


def _line(x1, y1, x2, y2, color, width, opacity=1.0, cap="round") -> str:
    return (
        f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
        f'stroke="{color}" stroke-width="{width:.2f}" stroke-linecap="{cap}" '
        f'opacity="{opacity:.2f}"/>'
    )


def render_svg(mol, highlights: list[tuple[set[int], str]] | None = None,
               width: int = VIEW_W, height: int = VIEW_H) -> str:
    """Draw a molecule as SVG. highlights is a list of (heavy atom indices, color)."""
    highlights = highlights or []
    m = Chem.Mol(mol)
    rdDepictor.Compute2DCoords(m)
    Chem.Kekulize(m, clearAromaticFlags=True)
    try:
        Chem.WedgeMolBonds(m, m.GetConformer())
    except Exception:
        pass

    conf = m.GetConformer()
    n_atoms = m.GetNumAtoms()
    pos = [(conf.GetAtomPosition(i).x, conf.GetAtomPosition(i).y) for i in range(n_atoms)]
    xs = [p[0] for p in pos]
    ys = [p[1] for p in pos]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 0.6)
    span_y = max(max_y - min_y, 0.6)
    pad_x = 56 if width >= 600 else 38
    pad_y = 46 if height >= 400 else 32
    scale = min((width - 2 * pad_x) / span_x, (height - 2 * pad_y) / span_y, 94.0)
    mid_x = (min_x + max_x) / 2
    mid_y = (min_y + max_y) / 2
    px = [width / 2 + (x - mid_x) * scale for x, _ in pos]
    py = [height / 2 - (y - mid_y) * scale for _, y in pos]

    highlight_atoms: list[tuple[int, str]] = []
    highlight_bonds: list[tuple[int, int, str]] = []
    for atom_set, color in highlights:
        atom_set = {i for i in atom_set if 0 <= i < n_atoms}
        for i in sorted(atom_set):
            highlight_atoms.append((i, color))
        for bond in m.GetBonds():
            a, b = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
            if a in atom_set and b in atom_set:
                highlight_bonds.append((a, b, color))

    font_size = _clamp(scale * 0.33, 12.5, 20.0)
    bond_width = _clamp(scale * 0.055, 2.2, 3.0)
    double_gap = _clamp(scale * 0.105, 3.2, 5.6)
    halo_width = _clamp(scale * 0.42, 15.0, 24.0)
    halo_radius = _clamp(scale * 0.27, 11.0, 20.0)
    wedge_half = _clamp(scale * 0.15, 4.6, 8.0)

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'class="structure-svg" role="img" aria-label="2D chemical structure" '
        f'preserveAspectRatio="xMidYMid meet">'
    )

    # 1. Highlight halos: thick strokes under bonds and soft discs under atoms.
    halo_parts: list[str] = []
    for a, b, color in highlight_bonds:
        halo_parts.append(_line(px[a], py[a], px[b], py[b], color, halo_width, HALO_OPACITY))
    for i, color in highlight_atoms:
        halo_parts.append(
            f'<circle cx="{px[i]:.2f}" cy="{py[i]:.2f}" r="{halo_radius:.2f}" '
            f'fill="{color}" opacity="{HALO_OPACITY:.2f}"/>'
        )
    parts.append('<g class="halos">' + "".join(halo_parts) + "</g>")

    # 2. Bonds.
    bond_parts: list[str] = []
    for bond in m.GetBonds():
        a, b = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        x1, y1, x2, y2 = px[a], py[a], px[b], py[b]
        dx, dy = x2 - x1, y2 - y1
        length = (dx * dx + dy * dy) ** 0.5
        if length < 0.01:
            continue
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux

        direction = bond.GetBondDir()
        is_wedge = direction == Chem.BondDir.BEGINWEDGE
        is_hash = direction == Chem.BondDir.BEGINDASH
        if is_wedge or is_hash:
            # RDKit stores wedge/hash bonds from the stereocentre outward, so the
            # narrow end is at the begin atom and the wide end at the end atom.
            color = atom_color(m.GetAtomWithIdx(a).GetSymbol())
            if is_wedge:
                base = 0.75
                ax, ay = x1 + nx * base, y1 + ny * base
                bx, by = x1 - nx * base, y1 - ny * base
                cx, cy = x2 - nx * wedge_half, y2 - ny * wedge_half
                dx2, dy2 = x2 + nx * wedge_half, y2 + ny * wedge_half
                bond_parts.append(
                    f'<polygon points="{ax:.2f},{ay:.2f} {bx:.2f},{by:.2f} '
                    f'{cx:.2f},{cy:.2f} {dx2:.2f},{dy2:.2f}" fill="{color}"/>'
                )
            else:
                steps = 6
                for step in range(steps):
                    t = 0.12 + 0.8 * step / (steps - 1)
                    cx = x1 + (x2 - x1) * t
                    cy = y1 + (y2 - y1) * t
                    half = 0.55 + wedge_half * 0.86 * t
                    bond_parts.append(
                        _line(cx - nx * half, cy - ny * half, cx + nx * half, cy + ny * half,
                              color, max(1.7, bond_width * 0.8))
                    )
            continue

        order = bond.GetBondTypeAsDouble()
        color_a = atom_color(m.GetAtomWithIdx(a).GetSymbol())
        color_b = atom_color(m.GetAtomWithIdx(b).GetSymbol())
        offsets = [0.0]
        if order == 2.0:
            offsets = [-double_gap / 2, double_gap / 2]
        elif order == 3.0:
            offsets = [-double_gap, 0.0, double_gap]
        elif order not in (1.0, 1.5):
            offsets = [0.0]

        for off in offsets:
            ox, oy = nx * off, ny * off
            sx1, sy1 = x1 + ox, y1 + oy
            sx2, sy2 = x2 + ox, y2 + oy
            mx, my = (sx1 + sx2) / 2, (sy1 + sy2) / 2
            bond_parts.append(_line(sx1, sy1, mx, my, color_a, bond_width))
            bond_parts.append(_line(mx, my, sx2, sy2, color_b, bond_width))

    parts.append('<g class="bonds">' + "".join(bond_parts) + "</g>")

    # 3. Atom labels, with a small paper-coloured plate behind each label.
    label_parts: list[str] = []
    for i, atom in enumerate(m.GetAtoms()):
        info = _atom_label(atom)
        if info is None:
            continue
        label, charge, _isotope = info
        color = atom_color(atom.GetSymbol())
        fs = font_size
        if len(label) >= 4:
            fs = font_size * 0.9
        width_est = len(label) * fs * 0.63 + fs * 0.42
        charge_text = ""
        if charge:
            charge_text = _charge_text(charge)
            width_est += fs * 0.42
        height_est = fs * 1.42
        x0 = px[i] - width_est / 2
        y0 = py[i] - height_est / 2
        label_parts.append(
            f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{width_est:.2f}" height="{height_est:.2f}" '
            f'rx="{fs * 0.32:.2f}" fill="{LABEL_BG}" opacity="0.97"/>'
        )
        # Without the charge the text is centred; with a charge it shifts left a little.
        text_x = px[i] - (fs * 0.17 if charge else 0)
        label_parts.append(
            f'<text x="{text_x:.2f}" y="{py[i]:.2f}" text-anchor="middle" '
            f'dominant-baseline="central" font-family="\'Public Sans\', Arial, sans-serif" '
            f'font-size="{fs:.2f}" font-weight="700" fill="{color}">{escape(label)}</text>'
        )
        if charge:
            charge_x = px[i] + width_est / 2 - fs * 0.34
            charge_y = py[i] - fs * 0.46
            label_parts.append(
                f'<text x="{charge_x:.2f}" y="{charge_y:.2f}" text-anchor="middle" '
                f'dominant-baseline="central" font-family="\'Public Sans\', Arial, sans-serif" '
                f'font-size="{fs * 0.66:.2f}" font-weight="700" fill="{color}">{escape(charge_text)}</text>'
            )

    parts.append('<g class="labels">' + "".join(label_parts) + "</g>")
    parts.append("</svg>")
    return "".join(parts)
