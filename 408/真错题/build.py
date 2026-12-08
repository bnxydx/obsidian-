import json, re, os

BASE = r"F:\obsidiannote\obsidian-\408"
OUTDIR = os.path.join(BASE, "真错题")
OUT_Q = os.path.join(OUTDIR, "408真题错题-题目.md")
OUT_A = os.path.join(OUTDIR, "408真题错题-答案.md")

d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'parsed.json'), encoding='utf-8'))

wrong = {
 2025: [1, 12, 15, 16, 22, 25, 28, 29, 30, 31, 34, 37, 38],
 2024: [6, 14, 18, 20, 31, 32, 36],
 2023: [3, 4, 6, 9, 14, 16, 19, 21, 23, 24, 25, 26, 31, 33, 34],
 2022: [5, 18, 20, 22, 31, 40],
 2021: [1, 11, 12, 15, 16, 17, 19, 22, 24, 29, 32, 33],
 2020: [13, 16, 19, 22, 23, 38, 40],
 2019: [3, 4, 6, 11, 17, 19, 21, 22, 23, 24, 29, 30, 32],
 2018: [3, 4, 8, 16, 18, 24, 28, 30, 31, 39],
 2017: [11, 13, 18, 20, 30, 31, 32, 34, 40],
 2016: [12, 17, 18, 21, 24, 27, 29, 30, 31, 32, 33, 34, 36, 40],
 2015: [15, 26, 28, 29, 32, 33, 35, 36, 40],
 2014: [5, 9, 16, 17, 19, 21, 22, 28, 30, 31, 38],
 2013: [3, 15, 16, 20, 27, 30, 31, 37, 38],
 2012: [4, 12, 14, 15, 16, 17, 18, 21, 24, 25],
 2011: [15, 31, 34, 35],
 2010: [9, 12, 24, 29],
 2009: [6, 13, 31, 34, 35],
}

def subject(n):
    return "数据结构" if n <= 11 else "计组" if n <= 22 else "操作系统" if n <= 32 else "计网"

CODE_HINT = re.compile(r'^\s*(int|for|while|if|char|short|unsigned|struct|return|void|printf|scanf|else|double|float|long)\b|;\s*$|^\s*[{}]\s*$')

def fmt_block(text):
    out = []
    prev_code = False
    for ln in text.split('\n'):
        st = ln.strip()
        if not st:
            out.append('')
            prev_code = False
            continue
        if st.startswith('![[') or re.match(r'^[A-D]\.\s', st) or st.startswith('#') or st.startswith('|'):
            out.append(st)
            prev_code = False
            continue
        if CODE_HINT.search(st):
            out.append('    ' + st)
            prev_code = True
        elif prev_code and (st.startswith(('count', 'a =', 'b =', 'x +=', '}', '{', 'i', 'j')) or st.endswith(';')):
            out.append('    ' + st)
        else:
            out.append(st)
            prev_code = False
    return '\n'.join(out)

q_parts, a_parts = [], []
total = 0
for y in sorted(wrong, reverse=True):
    nums = wrong[y]
    total += len(nums)
    q_parts.append(f"\n## {y}\n")
    a_parts.append(f"## {y}\n")
    cells = []
    for n in nums:
        q = d[str(y)].get(str(n))
        if not q:
            q_parts.append(f"### {y}-{n:02d}\n\n（未取到原题）\n")
            cells.append(f"**{y}-{n:02d}**　?")
            continue
        q_parts.append(f"### {y}-{n:02d}　【{subject(n)}】\n")
        q_parts.append(q['stem'])
        q_parts.append("")
        for k in "ABCD":
            v = q['opts'].get(k, '')
            if v:
                q_parts.append(f"{k}. {v}")
        q_parts.append("")
        cells.append(f"**{y}-{n:02d}**　{q['answer']}")
    for i in range(0, len(cells), 4):
        a_parts.append("　".join(cells[i:i+4]))
    a_parts.append("")

qbody = fmt_block("\n".join(q_parts))
qbody = re.sub(r'\n{3,}', '\n\n', qbody).strip()

out_q = f"""---
tags: [408, 真题, 错题]
---
# 408 真题错题 · 题目

> 共 {total} 题，按年份倒序。题号格式 `年份-题号`（如 `2025-12` = 2025 年真题选择题第 12 题）。
> 答案见 [[408真题错题-答案]]

"""
out_q += qbody + "\n"

head = f"""---
tags: [408, 真题, 错题, 答案]
---
# 408 真题错题 · 答案

> 共 {total} 题，只有答案。题目见 [[408真题错题-题目]]

## 答案速查

"""
for y in sorted(wrong, reverse=True):
    pairs = []
    for n in wrong[y]:
        q = d[str(y)].get(str(n))
        pairs.append(f"{n:02d}:{q['answer'] if q else '?'}")
    head += f"**{y}**　" + "　".join(pairs) + "\n\n"
head += "---\n\n" + "\n".join(a_parts)

open(OUT_Q, 'w', encoding='utf-8').write(out_q)
open(OUT_A, 'w', encoding='utf-8').write(head)
print("total", total)
print("markers in q body:", out_q.count('![['))
