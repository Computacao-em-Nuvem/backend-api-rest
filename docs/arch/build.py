import re, pathlib, sys

base = pathlib.Path(__file__).parent

GENERIC = {
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    "monitor": '<rect x="2.5" y="3.5" width="19" height="13" rx="2"/><path d="M8 21h8M12 16.5V21"/>',
    "phone": '<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M11 18h2"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "key": '<circle cx="8" cy="15" r="4.5"/><path d="M11.2 11.8L20 3M17 6l3 3M14.5 8.5l2 2"/>',
    "lock": '<rect x="4.5" y="10.5" width="15" height="10.5" rx="2"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/>',
    "shield": '<path d="M12 2.5l8 3v6c0 5-3.4 8.6-8 10-4.6-1.4-8-5-8-10v-6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.6-4.5M4 4v4h4M4 13a8 8 0 0 0 14.6 4.5M20 20v-4h-4"/>',
    "db": '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
}

def generic(name, color):
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{GENERIC[name]}</svg>')

def brand(name, color):
    svg = (base / "icons" / f"{name}.svg").read_text(encoding="utf-8")
    svg = re.sub(r"<title>.*?</title>", "", svg)
    return svg.replace("<svg ", f'<svg fill="{color}" ', 1)

def repl(m):
    parts = m.group(1).split(":")
    if parts[0] == "G":
        return generic(parts[1], parts[2])
    return brand(parts[0], parts[1])

template = sys.argv[1] if len(sys.argv) > 1 else "template.html"
target = sys.argv[2] if len(sys.argv) > 2 else "system-design.html"
html = (base / template).read_text(encoding="utf-8")
out = re.sub(r"\{\{([^}]+)\}\}", repl, html)
(base / target).write_text(out, encoding="utf-8")
print(f"ok: {target}")
