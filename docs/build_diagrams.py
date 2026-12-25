"""Generate exact SVG diagrams in the Discord-to-AI-Agent documentation style."""

from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "assets"
NAVY, SLATE, PURPLE = "#101827", "#334155", "#5865F2"
BLUE, GREEN, AMBER = "#1e40af", "#166534", "#92400e"
INK, MUTED, LINE = "#ffffff", "#cbd5e1", "#94a3b8"


def start(height, title, description):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" '
        f'viewBox="0 0 960 {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>',
        '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" '
        'orient="auto-start-reverse"><path d="M0 0 L8 4 L0 8" fill="#94a3b8"/></marker></defs>',
        f'<rect width="960" height="{height}" rx="20" fill="{NAVY}"/>',
        '<g font-family="Arial,sans-serif" text-anchor="middle">',
        text(480, 47, title, 28, bold=True),
    ]


def text(x, y, value, size=16, color=INK, bold=False):
    weight = ' font-weight="bold"' if bold else ""
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}"{weight}>{escape(value)}</text>'


def box(x, y, w, h, title, subtitle, color=SLATE):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{color}"/>'
            + text(x + w / 2, y + h / 2 - 4, title, 21, bold=True)
            + text(x + w / 2, y + h / 2 + 23, subtitle, 15, "#e2e8f0"))


def arrow(path, color=LINE, dashed=False):
    dash = ' stroke-dasharray="7 6"' if dashed else ""
    return (f'<path d="{path}" stroke="{color}" stroke-width="2.5" fill="none"'
            f'{dash} marker-end="url(#arrow)"/>')


def save(name, parts):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text("\n".join(parts + ["</g></svg>"]) + "\n")


def build():
    p = start(260, "Headline Detective", "Find companies named in financial news, resolve listings, and distinguish hypotheses.")
    p += [text(480, 85, "Which listed companies does this announcement affect?", 21, MUTED),
          box(42, 119, 270, 78, "LangGraph", "Evidence-aware decisions", PURPLE),
          box(345, 119, 270, 78, "A2A", "Remote ticker resolution", BLUE),
          box(648, 119, 270, 78, "Streamlit", "Inspectable findings", GREEN),
          text(480, 235, "One nano model call in live mode  |  Zero external calls in demo mode", 15, MUTED)]
    save("banner.svg", p)

    p = start(620, "Two services. One investigation.", "The detective delegates structured candidates to a separate resolver.")
    p += [box(260, 85, 440, 83, "Streamlit front end", "Headline, evidence, trace, JSON export", PURPLE),
          arrow("M480 168 V198 H230 V231"), text(360, 192, "A2A request", 14, MUTED),
          box(50, 240, 360, 132, "Headline Detective", "LangGraph · identify and classify", BLUE),
          text(230, 349, "Port 9010 · one model call maximum", 14, MUTED),
          box(550, 240, 360, 132, "Ticker Resolver", "LangGraph · exact identity lookup", PURPLE),
          text(730, 349, "Port 9011 · no model call", 14, MUTED),
          arrow("M410 283 H540"), text(480, 265, "Candidates", 14, MUTED),
          arrow("M550 331 H420"), text(480, 357, "Artifact", 14, MUTED),
          text(480, 311, "A2A", 18, bold=True),
          arrow("M230 372 V430"), arrow("M730 372 V430"),
          box(50, 440, 360, 85, "GPT-5 nano", "Structured entity extraction", SLATE),
          box(550, 440, 360, 85, "SEC ticker directory", "Listings, CIKs and exchanges", SLATE),
          text(480, 568, "Model proposes candidates; the directory supplies ticker identity.", 17, MUTED),
          text(480, 596, "Ticker identity is not proof of material exposure or headline accuracy.", 15, MUTED)]
    save("architecture.svg", p)

    p = start(860, "From headline to findings", "The conditional graph avoids delegation when there are no grounded candidates.")
    p += [box(220, 80, 520, 76, "Submit headline", "Choose illustrative demo or live investigation", PURPLE),
          arrow("M480 156 V185"),
          box(220, 194, 520, 84, "Extract entities", "Direct participants and indirect hypotheses", BLUE),
          arrow("M480 278 V305"),
          '<path d="M480 312 L674 377 L480 442 L286 377 Z" fill="#92400e"/>',
          text(480, 372, "Grounded", 21, bold=True), text(480,399,"candidates?",21,bold=True),
          arrow("M480 442 V472"), text(505, 462, "Yes", 14, MUTED),
          box(220, 480, 520, 76, "Delegate to resolver", "A2A discovery and streaming task", PURPLE),
          arrow("M480 556 V578"),
          box(220, 586, 520, 76, "Resolve ticker identity", "Matched / ambiguous / unresolved", SLATE),
          arrow("M480 662 V687"),
          arrow("M674 377 H855 V730 H748"), text(800, 365, "No · skip", 14, MUTED),
          box(220, 696, 520, 76, "Assemble result artifact", "Evidence, hypotheses, provenance, usage", GREEN),
          text(480, 816, "A ticker match validates identity, not the stated event.", 17, MUTED),
          text(480, 842, "No trade recommendations, market forecasts or invented tickers.", 15, MUTED)]
    save("workflow.svg", p)

    p = start(690, "What crosses the A2A boundary", "A JSON-RPC request initiates SSE updates and a resolution artifact.")
    p += [box(58, 85, 340, 78, "Detective client", "Delegates company candidates", BLUE),
          box(562, 85, 340, 78, "Resolver endpoint", "Owns the remote task", PURPLE),
          '<path d="M228 164 V598 M732 164 V598" stroke="#334155" stroke-width="2" stroke-dasharray="6 6"/>']
    exchanges = [
        (203, True, "GET /.well-known/agent-card.json", SLATE),
        (269, False, "Agent Card: skills and capabilities", SLATE),
        (335, True, "POST message/stream + candidates", AMBER),
        (401, False, "SSE: task ID and working updates", BLUE),
        (467, False, "SSE: resolution JSON artifact", PURPLE),
        (533, False, "SSE: completed status", GREEN),
    ]
    for y, forward, label, color in exchanges:
        p.append(arrow(f"M{228 if forward else 732} {y} H{732 if forward else 228}"))
        p.append(f'<rect x="278" y="{y-23}" width="404" height="43" rx="10" fill="{color}"/>')
        p.append(text(480, y + 4, label, 15, bold=True))
    p += [text(480, 612, "HTTP transports the data. JSON-RPC names the operation. SSE frames updates.", 16, MUTED),
          text(480, 642, "A2A defines the lifecycle. The receiving graph performs the work.", 16, MUTED),
          text(480, 672, "Protocol 0.3 JSON-RPC binding · local loopback only", 14, MUTED)]
    save("a2a-protocol.svg", p)


if __name__ == "__main__":
    build()
