"""Reconstruct a small public reference panel from video examples printed in Oriane reports.

Only read published figures, links and examples. Never run embedded JavaScript or fetch
source video, profile pictures or comments. Contact fields and full captions stay out.
"""
import argparse
import hashlib
import html
import json
import re
import statistics
import subprocess
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

BASE = 'https://www.oriane.xyz/reports/'
REPORTS = {
    'energy-drink-video-intelligence': ('Energy drinks', '2026-05 to 2026-08', 'Featured videos and high-engagement small accounts'),
    'beauty-in-movement': ('Beauty', '2026-03-01 to 2026-05-22', 'Featured brand and creator posts in 11 brand groups'),
    'tech-hiring-signals': ('Tech careers', 'Prior three months, calendar boundaries unspecified', 'Five skill categories with selected clips'),
    'whats-being-said-about-dubai': ('Dubai', '2026-05-03 to 2026-07-24', 'Top videos by view count'),
    'the-world-is-talking-about-carolina-herrera': ('Fragrance', '2026-02-14 to 2026-05-01', 'Top 12 clips and additional brand video examples'),
}
TAG_WORDS = set("""coffee tea drink soda food energy water mini fridge viral korean sports comedy sport bike jump
    surfing football race car racing creator summer perfume lip makeup beauty hair oil fragrance skin glow fragrance
    luxury dubai travel trip hotel beach restaurant music interview hiring job resume data portfolio developer tech""".split())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source(cache, slug):
    def fetch(url, file):
        if not file.exists():
            subprocess.run(['curl', '-fsS', '--max-time', '30', url, '-o', str(file)], check=True)
        return file.read_text(encoding='utf-8')

    page = fetch(BASE + slug, cache / slug)
    url = re.search(r'<iframe[^>]+src="([^"]+)"', page)[1]
    if not url.startswith('https://oriane-reports.s3.us-east-1.amazonaws.com/'):
        raise ValueError('Source location changed. Inspect the new link before retrieval.')
    content = cache / (slug + '.page')
    doc = fetch(url, content)
    topic, period, selection = REPORTS[slug]
    return doc, dict(topic=topic, url=BASE + slug, embedded_report=url, period=period, selection=selection,
                     retrieved_at=datetime.fromtimestamp(content.stat().st_mtime, timezone.utc).isoformat(),
                     sha256=digest(content.read_bytes()))


def number(text):
    if not text:
        return None
    match = re.fullmatch(r'([0-9.,]+)([KMB]?)', text.strip())
    return round(float(match[1].replace(',', '')) * 1000 ** (' KMB'.index(match[2] or ' ')))


def literal(doc, label):
    # These public report tables use JS object literals with a few unquoted field names.
    chunk = doc.split('const ' + label + '=', 1)[1].split('};', 1)[0] + '}'
    return json.loads(re.sub(r'([,{]\s*)([a-z]+):(?=["\[0-9])', r'\1"\2":', chunk))


def samples(doc, info):
    def row(handle, url, views, label, *, text=None, kind='caption', er=None, likes=None, comments=None,
            followers=None, published=None, thumbnail=None, rounded=False, language=None, verified=None):
        platform = 'instagram' if 'instagram.com/' in url else 'tiktok'
        url = url.replace('/@/video/', f'/@{handle}/video/').rstrip('/')
        if not re.fullmatch(r'https://www\.(?:tiktok\.com/@[\w.]+/video/\d+|instagram\.com/(?:reel|p)/[\w-]+)', url):
            raise ValueError(url)
        words = re.findall(r'\w+', text.casefold()) if text else []
        keywords = sorted(set(words) & TAG_WORDS)
        basis = None
        if er is not None:
            basis = 'interactions_per_view' if info['topic'] == 'Energy drinks' else 'reported_unspecified'
        return dict(id=platform + '_' + url.rsplit('/', 1)[-1], platform=platform, creator=handle,
                    url=url, source=info['url'], topic=info['topic'], thumbnail=thumbnail, language=language,
                    caption=label, caption_kind='reference_label', keywords=keywords, verified=verified,
                    views=views, likes=likes, comments=comments, shares=None, followers=followers, duration=None,
                    published_at=published, rounded_counts=rounded, engagement_basis=basis,
                    engagement_rate=round(er / 100, 7) if er is not None else None,
                    text_kind=kind if words else None, text_words=len(words) or None,
                    hashtags_count=text.count('#') if words else None, text_question=('?' in text) if words else None,
                    text_hash=digest(' '.join(words).encode()) if words else None)

    if info['topic'] == 'Energy drinks':
        for field in ['FEAT', 'GEMS']:
            for group, rows in literal(doc, field).items():
                brand = {'rb': 'Red Bull', 'mo': 'Monster Energy'}[group]
                label = 'Featured clip' if field == 'FEAT' else 'Small creator spotlight'
                for r in rows:
                    yield row(r['u'], r['url'], number(r['v']), f'{brand} · {label}', text=r.get('c'),
                              er=float(r['er'].strip('%')), followers=number(r.get('f')), thumbnail=r['t'], rounded=True)
    elif info['topic'] == 'Beauty':
        for field in ['TPO', 'TPE']:
            for group, rows in literal(doc, field).items():
                for r in rows:
                    label = 'Brand post' if field == 'TPO' else 'Creator mention'
                    yield row(r.get('cr', group), r['u'], r['v'], f'@{group} · {label}', text=r.get('c'),
                              er=r['e'], followers=r.get('cf'), published=r['d'])
    elif info['topic'] == 'Tech careers':
        groups = json.JSONDecoder().raw_decode(doc.split('window.__ORIANE_DATA__ = ', 1)[1])[0]
        for name, group in groups.items():
            for r in group['items']:
                yield row(r['user'], r['url'], r['views'], f'Tech hiring · {name.title()}', text=r.get('sp'),
                          kind='speech', er=r['er'], followers=r.get('followers'), likes=r.get('likes'),
                          comments=r.get('comments'), thumbnail=r['thumb'], verified=r.get('verified'))
    elif info['topic'] == 'Dubai':
        data = json.JSONDecoder().raw_decode(doc.split('const D = ', 1)[1])[0]
        for r in data['top_videos']:
            yield row(r['u'], r['url'], r['v'], 'Dubai · Featured post', text=r.get('cap'), er=r['er'], thumbnail=r['thumb'])
    elif info['topic'] == 'Fragrance':
        for url, block in re.findall(r'<a href="([^"]+)" [^>]*class="video-card">(.*?)</a>', doc, re.S):
            user = re.search(r'__handle">@([^<]+)', block)[1]
            stats = {k: number(v) for v, k in re.findall(r'<strong>([^<]+)</strong>(views|likes|comments)', block)}
            caption = re.search(r'__caption">(.+?)</p>', block, re.S)
            lang = re.search(r'__platform">[^<]* · ([a-z]+)<', block)
            yield row(user, url, stats['views'], 'Carolina Herrera · Featured post', rounded=True,
                      likes=stats.get('likes'), comments=stats.get('comments'), language=lang[1] if lang else None,
                      text=html.unescape(caption[1]) if caption else None)


def collect(cache, dest):
    sources, groups = [], defaultdict(list)
    for slug in REPORTS:
        doc, info = source(cache, slug)
        if info['topic'] == 'Energy drinks':
            rates = [float(v) / 100 for v in re.findall(
                r'bar-lab">(?:&lt;30s|30–60s|60–90s|&gt;90s)</div>.*?bar-val">([0-9.]+)%', doc)]
            if len(rates) != 8:
                raise ValueError('Duration chart changed')
            bands = [dict(band=name, red_bull=round(rates[i], 4), monster=round(rates[i+4], 4))
                     for i, name in enumerate(['<30s', '30–60s', '60–90s', '>90s'])]
            aggregate = dict(source=info['url'], bands=bands, basis='interactions_per_view',
                             scope='May–August 2026, TikTok + Instagram. Stratum sizes unavailable.')
        rows = list(samples(doc, info))
        info['candidate_rows'] = len(rows)
        sources.append(info)
        for row in rows:
            groups[row['id']].append(row)

    rows, conflicts = [], []
    for key, group in groups.items():
        counts = sorted({r['views'] for r in group})
        if len(counts) > 1:
            conflicts.append(dict(id=key, views=counts))
            continue
        rows.append(group[0])

    def write(name, payload):
        file = dest / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
        return digest(file.read_bytes())

    dates = [r['published_at'] for r in rows if r['published_at']]
    creators = Counter(r['creator'].casefold() for r in rows)
    text_hashes = Counter(r['text_hash'] for r in rows if r['text_hash'])
    summary = {
        'dataset': 'Oriane published video references', 'version': '1.0',
        'acquisition': 'Published examples on five Oriane report pages. These are not authenticated search results.',
        'sources': sources, 'candidate_rows': sum(len(g) for g in groups.values()),
        'key': 'platform plus platform video identifier', 'distinct_ids_before_exclusions': len(groups),
        'excess_duplicates': sum(len(g) - 1 for g in groups.values()),
        'excluded_conflicting_ids': conflicts, 'repeated_text_groups': sum(v > 1 for v in text_hashes.values()),
        'rows': len(rows), 'creators': len(creators), 'repeat_handles': sum(v > 1 for v in creators.values()),
        'creator_identity': 'Case-folded handle only. Identity across handles or platforms is unverified.',
        'platforms': Counter(r['platform'] for r in rows), 'topics': Counter(r['topic'] for r in rows),
        'missing': {field: sum(r[field] is None for r in rows) for field in rows[0]},
        'rounded_count_rows': sum(r['rounded_counts'] for r in rows),
        'known_post_dates': [min(dates), max(dates)],
        'views': {'min': min(r['views'] for r in rows), 'median': statistics.median(r['views'] for r in rows),
                  'max': max(r['views'] for r in rows)},
        'outcome_scope': 'Cumulative counts at report time, variable horizons. ER expressed as a fraction. Denominators may differ by report.',
        'limitations': [
            'Strong editorial selection. Featured and high-performing examples cannot estimate population base rates.',
            'No watch histories, complete cross-post identity, raw footage or fixed-horizon outcomes.',
            'Dates are sparse. Text statistics describe report excerpts. Caption fields are reference labels.',
            'K/M values were expanded, retaining a rounded flag. No engagement count imputation.',
            'Source posts may change or disappear. Handle inserted into incomplete TikTok links from the same record.',
            'Dubai describes ER as interactions divided by views in its overview. The video table lacks a separate definition and is conservatively tagged unspecified.',
        ],
        'files': {'data/oriane.json': write('data/oriane.json', rows),
                  'data/oriane_duration.json': write('data/oriane_duration.json', aggregate)},
    }
    appearance = dest / 'data/oriane_appearance.json'
    if appearance.is_file():
        vectors = json.loads(appearance.read_text())
        if vectors['panel_sha256'] == summary['files']['data/oriane.json']:
            summary["thumbnail_study"] = {
                "file": "data/oriane_appearance.json", "sha256": digest(appearance.read_bytes()),
                "retrieved_at": vectors["retrieved_at"], "method": vectors["method"],
                "linked": vectors["linked_candidates"], "measured": len(vectors["records"]),
                "http_errors": vectors["skipped"], "not_requested": vectors["unrequested"],
                "coverage": Counter(r["topic"] for r in rows if r["id"] in vectors["records"]),
                "limitations": "Static thumbnails only. Access errors stop collection for the affected source.",
            }
    write('research/manifest.json', summary)
    print(json.dumps({k:v for k,v in summary.items() if k != 'sources'}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', type=Path, help='Private directory holding public report pages')
    parser.add_argument('--out', type=Path, required=True, help='Separate directory to write the new panel')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        cache = args.cache or Path(tmp)
        cache.mkdir(parents=True, exist_ok=True)
        collect(cache, args.out)
