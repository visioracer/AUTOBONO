#!/usr/bin/env python3
"""Windshield flyers (A4) for AUTOBONO cars, built from the autobazar.eu listings.

Usage:  python3 flyers/make_flyers.py            # all current listings
        python3 flyers/make_flyers.py karoq q2   # only listings whose title matches
Output: flyers/out/<car>.pdf  +  flyers/out/vsetky_letaky.pdf
Needs:  pip install segno ; Chromium (CHROME env var or /opt/pw-browsers/chromium)
"""
import base64, html, json, os, re, subprocess, sys, tempfile, urllib.request
import segno

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
CHROME = os.environ.get("CHROME", "/opt/pw-browsers/chromium")
UA = {"User-Agent": "Mozilla/5.0"}
LOGO = "data:image/png;base64," + base64.b64encode(open(os.path.join(HERE, "assets", "autobono_logo.png"), "rb").read()).decode()


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf-8")


def next_data(page):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    return json.loads(m.group(1))


def listings():
    urls = sorted(set(re.findall(r"https://www\.autobazar\.eu/detail/[^\"\\]+/", fetch(CFG["dealer_url"]))))
    for u in urls:
        ad = next_data(fetch(u))["props"]["pageProps"]["advertisement"]
        ad["url"] = u
        yield ad


# ---------- text helpers ----------
def money(v):
    return f"{int(round(v)):,}".replace(",", " ") + " €"


def km(v):
    return f"{int(v):,}".replace(",", " ") + " km"


def subtitle(ad):
    head = f"{ad['brandValue']} {ad['carModelValue']}"
    rest = ad["title"][len(head):] if ad["title"].startswith(head) else ad["title"]
    junk = re.compile(r"^(\d+kW/\d+HP|[AM]\d|A/T|EU6)$", re.I)
    return head, " ".join(t for t in rest.split() if not junk.match(t))


def gearbox(ad):
    g = ad.get("gearboxValue") or ""
    return g.replace("automatická", "automat").replace("manuálna", "manuál")


def highlights(ad):
    raw = (ad.get("otherEquipment") or "").strip()
    items = [l.strip(" –-•\t") for l in raw.splitlines()] if "\n" in raw else [x.strip() for x in raw.split(",")]
    items = [i for i in items if i and not re.match(r"^\d+x kľúč", i)]
    return items[: CFG["max_highlights"]]


def badges(ad):
    d = (ad.get("description") or "") + " " + (ad.get("otherEquipment") or "") + " " + (ad.get("additionalInformationValue") or "")
    b = []
    if re.search(r"nelakovan|originálny lak|bez lakovania|pôvodný lak", d, re.I): b.append("Nelakované")
    if re.search(r"servisn\w+ (histór|knižk)|servisovan", d, re.I): b.append("Servisná história")
    b.append("Aj na splátky")
    b.append("Možnosť rozšírenej záruky")
    return b


def qr_svg(url):
    return segno.make(url, error="m").svg_inline(scale=6, dark="#040707", border=0)


# ---------- page ----------
CSS = """
@page { size: A4; margin: 0 }
* { box-sizing: border-box; margin: 0; padding: 0 }
body { font-family: Inter, 'DejaVu Sans', sans-serif; color: #040707; -webkit-print-color-adjust: exact }
.page { width: 210mm; height: 297mm; padding: 12mm 13mm 11mm; display: flex; flex-direction: column; page-break-after: always; overflow: hidden }
.top { display: flex; justify-content: space-between; align-items: center; border-bottom: 1.2mm solid #040707; padding-bottom: 4mm }
.brand { height: 12mm; display: block }
.sale { font-size: 6mm; font-weight: 800; letter-spacing: 1.2mm; color: #fff; background: #2998b3; padding: 2.4mm 5mm; border-radius: 2mm }
h1 { font-size: 16mm; line-height: 1.02; font-weight: 900; letter-spacing: -.5mm; margin-top: 6mm }
.sub { font-size: 7mm; font-weight: 600; color: #4a5b6c; margin-top: 2mm }
.price { margin-top: 5mm; display: flex; align-items: baseline; gap: 5mm; flex-wrap: wrap }
.price b { font-size: 24mm; font-weight: 900; color: #2998b3; letter-spacing: -.8mm; line-height: 1 }
.price i { font-style: normal; font-size: 5mm; color: #4a5b6c; font-weight: 600 }
.specs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 2.5mm; margin-top: 6mm }
.spec { border: .5mm solid #c9d3dd; border-radius: 2.5mm; padding: 2.8mm 3.5mm }
.spec small { display: block; font-size: 3.4mm; text-transform: uppercase; letter-spacing: .4mm; color: #6b7c8c; font-weight: 700 }
.spec div { font-size: 6.2mm; font-weight: 800; margin-top: .6mm; white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
.mid { display: grid; grid-template-columns: 1.35fr 1fr; gap: 7mm; margin-top: 6mm; flex: 1; min-height: 0; overflow: hidden }
.mid > div { min-height: 0; overflow: hidden }
h2 { font-size: 4mm; text-transform: uppercase; letter-spacing: .6mm; color: #6b7c8c; margin-bottom: 2.5mm }
ul { list-style: none }
.eq li { font-size: 4.5mm; line-height: 1.3; padding: 1.1mm 0 1.1mm 5.5mm; position: relative; border-bottom: .3mm solid #e3e9ef }
.eq li::before { content: ""; position: absolute; left: 0; top: 2.9mm; width: 2.2mm; height: 2.2mm; background: #040707; border-radius: 50% }
.bd li { font-size: 5.4mm; font-weight: 800; line-height: 1.2; padding: 1.8mm 0 1.8mm 8.5mm; position: relative }
.bd li::before { content: "✓"; position: absolute; left: 0; top: 1.8mm; color: #fff; background: #2998b3; width: 6.5mm; height: 6.5mm; border-radius: 50%; font-size: 4.4mm; text-align: center; line-height: 6.5mm }
.foot { display: flex; gap: 6mm; align-items: center; background: #040707; color: #fff; border-radius: 3mm; padding: 4.5mm 6mm; margin-top: 4mm }
.qr { background: #fff; padding: 2.5mm; border-radius: 2mm; width: 36mm; height: 36mm; flex: none }
.qr svg { width: 100%; height: 100% }
.call small { font-size: 3.8mm; text-transform: uppercase; letter-spacing: .6mm; opacity: .75; font-weight: 700 }
.call .ph { font-size: 9mm; font-weight: 900; letter-spacing: -.2mm; line-height: 1.15 }
.call p { font-size: 3.9mm; opacity: .9; margin-top: 1.6mm; line-height: 1.35 }
.qrnote { font-size: 3.4mm; opacity: .8; margin-top: 1.2mm }
"""


# drop equipment lines that would not fit above the contact box
FIT = """document.querySelectorAll('.mid > div:first-child').forEach(c => {
  const ul = c.querySelector('ul');
  while (ul.lastElementChild && c.scrollHeight > c.clientHeight) ul.lastElementChild.remove();
});"""


def page(ad):
    e = html.escape
    head, sub = subtitle(ad)
    eng = ad.get("engineCapacity")
    kw = ad.get("enginePower")
    specs = [
        ("Rok výroby", f"{int(ad['monthValue']):02d}/{ad['yearValue']}" if ad.get("monthValue") else str(ad["yearValue"])),
        ("Nájazd", km(ad["mileage"])),
        ("Výkon", f"{kw} kW / {round(kw * 1.36)} k" if kw else "–"),
        ("Palivo", (ad.get("fuelValue") or "–").replace("Diesel", "Nafta") + (f" {eng / 1000:.1f} l" if eng else "")),
        ("Prevodovka", gearbox(ad)),
        ("Pohon", "4x4" if ad.get("driveValue") == "4x4" else (ad.get("driveValue") or "–") + (" náhon" if ad.get("driveValue") in ("Predný", "Zadný") else "")),
    ]
    phones = "<br>".join(e(p) for p in CFG["phones"])
    vat = " · možný odpočet DPH" if "odpočet DPH" in (ad.get("additionalInformationValue") or "") else ""
    return f"""
<section class="page">
  <div class="top"><img class="brand" src="{LOGO}" alt="AUTOBONO"><div class="sale">NA PREDAJ</div></div>
  <h1>{e(head)}</h1>
  <div class="sub">{e(sub)}</div>
  <div class="price"><b>{money(ad['price'])}</b><i>konečná cena{vat}</i></div>
  <div class="specs">{''.join(f'<div class="spec"><small>{e(k)}</small><div>{e(v)}</div></div>' for k, v in specs)}</div>
  <div class="mid">
    <div><h2>Výbava</h2><ul class="eq">{''.join(f'<li>{e(h)}</li>' for h in highlights(ad))}</ul></div>
    <div><h2>Prečo u nás</h2><ul class="bd">{''.join(f'<li>{e(b)}</li>' for b in badges(ad))}</ul></div>
  </div>
  <div class="foot">
    <div class="qr">{qr_svg(ad['url'])}</div>
    <div class="call">
      <small>Zavolajte – radi vám auto ukážeme</small>
      <div class="ph">{phones}</div>
      <p>{e(CFG['viewing_note'])}<br>{e(CFG['viewing_address'])} · {e(CFG['web'])}</p>
      <div class="qrnote">Naskenujte QR kód: všetky fotky, výbava a servisná história.</div>
    </div>
  </div>
</section>"""


def slug(s):
    s = s.lower().translate(str.maketrans("áäčďéíľĺňóôŕšťúýž", "aacdeillnoorstuyz"))
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def render(pages_html, pdf):
    doc = f'<!doctype html><html lang="sk"><meta charset="utf-8"><style>{CSS}</style><body>{pages_html}<script>{FIT}</script></body></html>'
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(doc)
    subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", f"file://{f.name}"], check=True, capture_output=True)
    os.unlink(f.name)


def main():
    os.makedirs(OUT, exist_ok=True)
    flt = [a.lower() for a in sys.argv[1:]]
    ads = [a for a in listings() if not flt or any(x in a["title"].lower() for x in flt)]
    for ad in ads:
        render(page(ad), os.path.join(OUT, slug(ad["title"])[:60] + ".pdf"))
        print("✓", ad["title"], money(ad["price"]))
    if len(ads) > 1:
        render("".join(page(a) for a in ads), os.path.join(OUT, "vsetky_letaky.pdf"))
    print(f"{len(ads)} letákov → {OUT}")


if __name__ == "__main__":
    main()
