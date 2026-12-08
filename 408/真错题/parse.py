import re, html, json, os, io

YEARS = list(range(2009, 2026))
OUTDIR = r"F:\obsidiannote\obsidian-\408\真错题"
IMGDIR = os.path.join(OUTDIR, "图片")
os.makedirs(IMGDIR, exist_ok=True)

TOKEN = re.compile(r'<(/?)([a-zA-Z0-9]+)([^>]*)>', re.S)

def attrs_of(a):
    d = {}
    for m in re.finditer(r'([a-zA-Z\-]+)=("([^"]*)"|\'([^\']*)\'|([^\s>]*))', a):
        d[m.group(1)] = m.group(3) if m.group(3) is not None else (m.group(4) if m.group(4) is not None else m.group(5))
    return d

def parse_tree(frag):
    root = []
    stack = [root]
    pos = 0
    for m in TOKEN.finditer(frag):
        if m.start() > pos:
            txt = frag[pos:m.start()]
            if txt:
                stack[-1].append(txt)
        pos = m.end()
        closing, tag, a = m.group(1), m.group(2), m.group(3)
        tag = tag.lower()
        if tag in ('br', 'img', 'hr', 'input', 'meta', 'link'):
            stack[-1].append((tag, attrs_of(a), []))
            continue
        if closing:
            if len(stack) > 1:
                stack.pop()
        else:
            node = (tag, attrs_of(a), [])
            stack[-1].append(node)
            stack.append(node[2])
    if frag[pos:]:
        stack[-1].append(frag[pos:])
    return root

def walk(nodes, ctx):
    out = []
    for n in nodes:
        if isinstance(n, str):
            out.append(n)
            continue
        tag, at, ch = n
        cls = at.get('class', '')
        cl = cls.split()
        inner = walk(ch, ctx)
        if tag == 'span' and 'katex' in cl:
            out.append('$' + inner + '$')
        elif tag == 'span' and 'mspace' in cl:
            out.append(' ')
        elif tag == 'span' and ('pstrut' in cl or 'strut' in cl or 'vlist' in cl or 'vlist-t' in cl or 'vlist-r' in cl):
            out.append('')
        elif tag == 'svg':
            out.append('')
        elif tag == 'br':
            out.append('\n')
        elif tag in ('p', 'div', 'pre', 'table', 'thead', 'tbody', 'ul', 'ol', 'h6'):
            out.append('\n' + inner + '\n')
        elif tag in ('td', 'th'):
            out.append(' ' + inner + ' | ')
        elif tag == 'tr':
            out.append('\n| ' + inner)
        elif tag == 'img':
            out.append(inner)  # pre-rendered marker
        else:
            out.append(inner)
    return ''.join(out)

def convert_msupsub(s):
    out = []
    pos = 0
    while True:
        i = s.find('<span class=msupsub>', pos)
        if i < 0:
            i = s.find('<span class="msupsub">', pos)
            if i < 0:
                out.append(s[pos:])
                break
        out.append(s[pos:i])
        depth = 0
        j = i
        end = None
        limit = min(len(s), i + 4000)
        while j < limit:
            mo = re.match(r'<span\b[^>]*>', s[j:])
            mc = re.match(r'</span>', s[j:])
            if mo:
                depth += 1
                j += mo.end()
            elif mc:
                depth -= 1
                j += mc.end()
                if depth == 0:
                    end = j
                    break
            else:
                j += 1
        if end is None:
            e2 = s.find('</span></span></span>', i)
            end = e2 + len('</span></span></span>') if e2 > 0 else limit
        block = s[i:end]
        top = re.search(r'top:\s*(-?[\d.]*)em', block)
        is_sup = True
        if top:
            try:
                is_sup = float(top.group(1)) < 0
            except ValueError:
                pass
        inner = re.sub(r'<span\b[^>]*>', '', block)
        inner = inner.replace('</span>', '')
        inner = html.unescape(inner).replace('\u200b', '')
        inner = re.sub(r'\s+', ' ', inner).strip()
        if inner:
            out.append(('^{' + inner + '}') if is_sup else ('_{' + inner + '}'))
        pos = end
    return ''.join(out)

def extract_svgs(frag):
    """Return list of svg strings at top level."""
    svgs = []
    pos = 0
    while True:
        i = frag.find('<svg', pos)
        if i < 0:
            break
        # find matching </svg> (svg can't nest)
        j = frag.find('</svg>', i)
        if j < 0:
            break
        svg = frag[i:j + 6]
        svgs.append(svg)
        pos = j + 6
    return svgs

def _fo_to_text(m):
    """Convert a <foreignObject> HTML label into a plain <text> element."""
    fo = m.group(0)
    tm = re.search(r'transform="translate\(([-\d.]+)[ ,]([-\d.]+)\)"', fo)
    tx, ty = (float(tm.group(1)), float(tm.group(2))) if tm else (0.0, 0.0)
    upm = re.search(r'style="[^"]*padding-top:\s*([\d.]+)px', fo)
    pt = float(upm.group(1)) if upm else 0.0
    # width from the wrapper div's style (px) if present
    wm = re.search(r'width:\s*([\d.]+)px[^"]*padding-top', fo)
    w = float(wm.group(1)) if wm else 0.0
    if not w:
        wm2 = re.search(r'<foreignObject[^>]*width="([\d.]+)"', fo)
        w = float(wm2.group(1)) if wm2 else 0.0
    # font-size: prefer the <font style> inside the label text, else inline-block div
    fm = re.search(r'<font[^>]*font-size:\s*([\d.]+)px', fo)
    if not fm:
        fm = re.search(r'display:\s*inline-block;\s*font-size:\s*([\d.]+)px', fo)
    fs = float(fm.group(1)) if fm else 12.0
    if fs <= 0:
        fs = 12.0
    cm = re.search(r'color:\s*([^;"]+)', fo)
    color = cm.group(1).strip() if cm else 'rgb(0,0,0)'
    body = re.sub(r'<image\b[^>]*>', '', fo)
    txt = re.sub(r'<[^>]+>', ' ', body)
    txt = html.unescape(txt)
    txt = re.sub(r'\s+', ' ', txt).strip()
    if not txt:
        return ''
    x = tx + w / 2
    y = ty + pt + fs * 0.35
    esc = (txt.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" '
            f'font-family="Helvetica,Arial,sans-serif" font-size="{fs:.1f}" fill="{color}">{esc}</text>')

def svg_to_file(svg, path):
    m = re.search(r'<svg\b([^>]*)>', svg)
    a = m.group(1)
    wm = re.search(r'width="?([\d.]+)', a)
    hm = re.search(r'height="?([\d.]+)', a)
    w = float(wm.group(1)) if wm else 400
    h = float(hm.group(1)) if hm else 300
    inner = svg[m.end():svg.rfind('</svg>')]
    inner = re.sub(r'<foreignObject\b.*?</foreignObject>', _fo_to_text, inner, flags=re.S)
    inner = re.sub(r'<image\b[^>]*>', '', inner)
    doc = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
           '<rect width="100%" height="100%" fill="#ffffff"/>'
           f'{inner}</svg>')
    doc = doc.replace('<!doctype html>', '').replace('<!DOCTYPE html>', '')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(doc)

def frag_to_md(frag, year, qno):
    if not frag:
        return ''
    # harvest svgs
    svgs = extract_svgs(frag)
    frag_wo_svg = frag.replace('<!doctype html>', '').replace('<!DOCTYPE html>', '')
    frag_wo_svg = re.sub(r'<svg\b.*?</svg>', '<span class=FIGMARK></span>', frag_wo_svg, flags=re.S)
    # remove the wrapper divs that only contained the svg
    frag_wo_svg = re.sub(r'<div class=svg-wrapper><div class=svg-container[^>]*>\s*<span class=FIGMARK></span>\s*</div>\s*</div>', '\n\nFIGMARK\n\n', frag_wo_svg)
    frag_wo_svg = re.sub(r'<div class=svg-wrapper><div class=svg-container[^>]*>\s*</div>\s*</div>', '', frag_wo_svg)
    frag_wo_svg = re.sub(r'<span class=FIGMARK></span>', '\n\nFIGMARK\n\n', frag_wo_svg)
    # imgs
    def rep_img(m):
        src = re.search(r'src=("([^"]*)"|([^\s>]*))', m.group(0))
        s = src.group(2) or src.group(3) if src else None
        if not s:
            return ''
        url = s if s.startswith('http') else 'http://www.csgraduates.com' + s
        return f'\n\nIMG::{url}\n\n'
    frag_wo_svg = re.sub(r'<img\b[^>]*>', rep_img, frag_wo_svg)
    frag_wo_svg = convert_msupsub(frag_wo_svg)
    tree = parse_tree(frag_wo_svg)
    t = walk(tree, None)
    t = html.unescape(t).replace('\u200b', '').replace('\ufeff', '')
    lines = []
    for ln in t.split('\n'):
        ln = re.sub(r'[ \t]+', ' ', ln).strip()
        if ln.startswith('![['):
            lines.append(ln)
            continue
        if ln.startswith('|'):
            ln = re.sub(r'^\|\s*', '| ', ln)
            ln = re.sub(r'\s*\|\s*$', ' |', ln)
            ln = re.sub(r'\s*\|\s*', ' | ', ln)
        if ln:
            lines.append(ln)
    t = '\n'.join(lines)
    t = re.sub(r'\s*\^\s*\{', '^{', t)
    t = re.sub(r'\$\s+', '$', t)
    t = re.sub(r'\s+\$', '$', t)
    t = re.sub(r'\n{3,}', '\n\n', t)
    t = t.strip()
    # replace markers with image embeds
    if 'FIGMARK' in t:
        parts = t.split('FIGMARK')
        pieces = []
        name_base = f'{year}_{qno}'
        filelist = []
        for idx, svg in enumerate(svgs):
            fn = f'{name_base}_{idx + 1}.svg'
            svg_to_file(svg, os.path.join(IMGDIR, fn))
            filelist.append(f'![[真错题/图片/{fn}|600]]')
        # distribute markers
        rebuilt = parts[0]
        for k, p in enumerate(parts[1:]):
            marker = filelist[k] if k < len(filelist) else ''
            rebuilt += ('\n\n' + marker + '\n\n') + p
        t = rebuilt
    # imgs downloaded
    def rep_img_marker(m):
        url = m.group(1)
        fn = f'{year}_{qno}_img_{abs(hash(url)) % 10000}.png'
        local = os.path.join(IMGDIR, fn)
        try:
            import urllib.request
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            with open(local, 'wb') as f:
                f.write(data)
            return f'![[真错题/图片/{fn}]]'
        except Exception:
            return f'（图见原题：{url}）'
    t = re.sub(r'IMG::(\S+)', rep_img_marker, t)
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()

def parse_year(y):
    s = open(f'raw/{y}.html', encoding='utf-8', errors='ignore').read()
    start = s.find('<h5 id=1>')
    body = s[start:]
    parts = re.split(r'<h5 id=(\d+)>', body)
    out = {}
    for i in range(1, len(parts) - 1, 2):
        num = int(parts[i])
        if num > 40:
            continue
        chunk = parts[i + 1]
        chunk = re.sub(r'^' + str(num) + r'</h5>', '', chunk)
        m = re.search(r'data-answer=([A-D])', chunk)
        ans = m.group(1) if m else None
        m = re.search(r'(.*?)<div class="?choice-container', chunk, flags=re.S)
        stem_html = m.group(1) if m else chunk
        stem = frag_to_md(stem_html, y, num)
        opts = {}
        for om in re.finditer(r'<label class=choice-option>(.*?)</label>', chunk, flags=re.S):
            o = om.group(1)
            lm = re.search(r'value=([A-D])', o)
            if not lm:
                continue
            key = lm.group(1)
            tm = re.search(r'<span class=choice-text>(.*)</span>\s*$', o, flags=re.S)
            txt_html = tm.group(1) if tm else o
            t = frag_to_md(txt_html, y, f'{num}opt{key}')
            t = re.sub(r'^[A-D][\.、]\s*', '', t).strip()
            t = t.replace('\n', ' ')
            t = re.sub(r' +', ' ', t)
            opts[key] = t
        out[num] = {'stem': stem, 'opts': opts, 'answer': ans}
    return out

if __name__ == '__main__':
    data = {str(y): parse_year(y) for y in YEARS}
    json.dump(data, open('parsed.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('ok', sum(len(v) for v in data.values()))
    print('imgs', len(os.listdir(IMGDIR)))
