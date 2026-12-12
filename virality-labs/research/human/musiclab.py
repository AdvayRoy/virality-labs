"""Recompute descriptive contrasts from MusicLab's published aggregate evidence.

Default mode uses the bundled aggregate chart readings. Optionally verify the
readings against the original CC0 figure and table. No participant data.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
FIGURE_SHA256 = "64e86b6bfe2785f570961075cdc4bbfd83362c14e63f600618a17848c6252639"
PAPER = "https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0033785"
SOURCES = [
    dict(label="Salganik, Dodds & Watts (2006) · original experiments and methods",
         url="https://www.princeton.edu/~mjs3/salganik_dodds_watts06_full.pdf"),
    dict(label="Salganik, Dodds & Watts (2006) · participants and listens, Table S2",
         url="https://www.princeton.edu/~mjs3/salganik_dodds_watts06_som.pdf#page=6"),
    dict(label="Krumme et al. (2012) · Table 1, observed SDW column", url=PAPER+"#pone-0033785-t001"),
    dict(label="Krumme et al. (2012) · Figure S4, observed SDW curves",
         url="https://doi.org/10.1371/journal.pone.0033785.s004"),
]
# Table 1 values in the SDW column, NEVER the fitted Polya simulation column.
# In each pair the first value is the independent reference.
CONDITIONS = [
    ("Download counts on a random grid", 7149, 0.25, 0.35),
    ("Download counts and popularity ranking", 7192, 0.20, 0.51),
]


# Original Table S2. Entries give (participants, listens), independent first.
LISTENS = [
    ((1441, 5394), (5708, 21971)),
    ((1446, 5643), (5746, 20217)),
]


def check_table(path):
    article = ElementTree.parse(path)
    if not any("CC0" in "".join(lic.itertext()) for lic in article.iter("license")):
        raise ValueError("Expected CC0 article")
    table = next(t for t in article.iter("table-wrap") if t.get("id") == "pone-0033785-t001")
    rows = [[" ".join("".join(c.itertext()).split()) for c in row] for row in table.iter("tr")]
    if rows[1][2] != "SDW":
        raise ValueError("The expected column has changed")
    for label, index in (("Inequality NS", 2), ("Inequality (mean)", 3)):
        if [float(r[2]) for r in rows if r[0] == label] != [c[index] for c in CONDITIONS]:
            raise ValueError("Published values differ from bundled transcription")


def digitize(path):
    from PIL import Image  # optional, only for the source check

    if sha256(path.read_bytes()).hexdigest() != FIGURE_SHA256:
        raise ValueError("Expected the original PLOS ONE Figure S4 TIFF")
    im = Image.open(path).convert("RGB")
    pixels = im.load()

    def gray(x, y):
        colors = pixels[x, y]
        return min(colors) > 180 and max(colors) < 255 and max(colors)-min(colors) < 10

    def blue(x, y):
        r, g, b = pixels[x, y]
        return b - max(r, g) > 20

    panels = []
    # Crop boundaries chosen by inspecting the four-by-four, 830 by 640 figure.
    for ymin, ymax in [(20, 139), (165, 296), (325, 453), (480, 606)]:
        for xmin, xmax in [(105, 259), (289, 446), (477, 637), (660, 814)]:
            xs, ys = range(xmin, xmax), range(ymin, ymax)
            # Find the gray plot frame, including a possible two-pixel edge.
            frame = [y for y in ys if sum(gray(x, y) for x in xs) > 90]
            top = mean(y for y in frame if y < ymin+25)
            bottom = mean(y for y in frame if y > ymax-25)
            right = max(x for x in xs if sum(gray(x, y) for y in ys) > 60)
            traces = []
            # Exclude the legend. Use the last 3 visible blue columns within
            # 5 pixels of the right frame, excluding the frame itself.
            for x in range(right-1, right-6, -1):
                hits = [y for y in ys if y > top+18 and blue(x, y)]
                if hits:
                    if max(hits)-min(hits) > 4:
                        raise ValueError("Ambiguous blue curve")
                    traces.append([x, median(hits)])
            if len(traces) < 3 or not 105 < bottom-top < 120:
                raise ValueError("Insufficient trace or invalid plot scale")
            panels.append(dict(top=top, bottom=bottom, right=right, trace=traces[:3]))
    return panels


def score(panel, pixel_offset=0):
    center = median(y for _, y in panel["trace"])
    return (panel["bottom"] - center - pixel_offset) / (panel["bottom"] - panel["top"])


def summarize(panels):
    if len(panels) != 16:
        raise ValueError("Figure S4 must have 16 panels")
    out = []
    for idx, (label, n, reference, published) in enumerate(CONDITIONS):
        (n_control, listens_control), (n_social, listens_social) = LISTENS[idx]
        if n_control+n_social != n or listens_control+listens_social != (27365, 25860)[idx]:
            raise ValueError("Arm totals differ from Table S2")
        control_rate = listens_control / n_control
        social_rate = listens_social / n_social
        group = panels[8*idx:8*(idx+1)]
        estimates = [score(panel) for panel in group]
        # A deliberate adverse shift in every chart reading. This measures
        # sensitivity to image resolution, not sampling uncertainty.
        shifted = [score(panel, pixel_offset=2) for panel in group]
        leave_one = [mean(estimates[:i]+estimates[i+1:]) for i in range(8)]
        out.append(dict(
            id=idx+1, label=label, participants=n, worlds=len(estimates),
            independent_gini=reference, social_gini=published,
            delta_gini=round(published-reference, 2),
            independent_listens_per_person=round(control_rate, 2),
            social_listens_per_person=round(social_rate, 2),
            listens_change_pct=round(100*(social_rate/control_rate-1), 1),
            endpoint_gini=[round(e, 2) for e in estimates],
            endpoint_mean=round(mean(estimates), 2),
            endpoint_min=round(min(estimates), 2), endpoint_max=round(max(estimates), 2),
            worlds_above_reference=sum(e > reference for e in estimates),
            worlds_above_reference_after_2px_shift=sum(e > reference for e in shifted),
            leave_one_out_mean_range=[round(min(leave_one), 2), round(max(leave_one), 2)],
            leave_one_out_min_delta=round(min(leave_one)-reference, 2),
        ))
    return dict(
        study="MusicLab", evidence_type="Secondary analysis of published human experiment aggregates",
        participants=sum(e["participants"] for e in out), songs=48,
        metric="Gini coefficient of download shares. Higher values mean downloads concentrate on fewer songs.",
        experiments=out,
        endpoint_method="Approximate blue-curve readings near 2,500 listens per market in Figure S4. Published means use Table 1.",
        interpretation="Downloads concentrated on fewer songs in both experiments. Average listens per person rose with visible counts on the grid and fell with counts plus ranking.",
        limitation="Volunteer music listeners saw counts or ranked lists. These experiments cannot estimate a friend's effect on video watching or validate the simulator.",
        model_validation=False, used_for_calibration=False,
        sources=SOURCES, source_figure_sha256=FIGURE_SHA256,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figure", type=Path, help="Verify Figure S4 readings against a local TIFF")
    parser.add_argument("--article", type=Path, help="Verify Table 1 against local PLOS XML")
    parser.add_argument("--check", action="store_true", help="Compare calculation with saved summary")
    args = parser.parse_args()
    readings = json.loads((HERE/"readings.json").read_text())
    if args.figure and digitize(args.figure) != readings:
        raise SystemExit("Chart readings do not match the bundled aggregates")
    if args.article:
        check_table(args.article)
    summary = summarize(readings)
    if args.check:
        if summary != json.loads((HERE/"summary.json").read_text()):
            raise SystemExit("Recalculation differs from saved summary")
        print("Reproduced both experiments and all 16 market readings")
    else:
        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
