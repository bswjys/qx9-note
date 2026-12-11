#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""장신대 모의고사 빌드 → QX 노트 평문(app.src.html) → 암호문(app.enc.json)까지 한 번에

    python3 sync_app.py      # ../../downloads/장신대_신대원_성경모의고사.html 을 읽어 잠근 앱을 다시 만든다

하는 일
  1) 중립 명칭 — 제목·브랜드·백업 파일 이름에서 ‘장신대’·‘신대원’을 빼고 ‘QX 노트’로 바꾼다.
  2) 검색 차단·홈 화면 앱 머리말 — robots/googlebot noindex, referrer, manifest·아이콘 링크를 넣는다
     (빌드물에는 없는 QX 노트 전용 설정).
  3) 아이폰 화면 고정 — viewport 확대 금지를 켜고, 가로 넘침·입력칸 확대를 막는 CSS 를 넣는다.
  4) 서비스워커 등록 스크립트를 </body> 앞에 넣는다.
  5) 옮긴 뒤 남은 ‘장신대’·‘신대원’ 문자열이 없는지 확인한다(검색 노출 방지).
  6) 평문은 app.src.html 로만 쓴다(.gitignore — 커밋 금지). index.html 은 잠금 화면이라 건드리지 않는다.
  7) encrypt_app.py 로 app.src.html 을 AES-256-GCM(+gzip) 암호화해 app.enc.json 을 만든다.
     비밀번호는 .vault_key(커밋 금지) / QX_NOTE_PASS / --password 순서로 찾는다.
  8) sw.js 의 CACHE 판을 하나 올려 예전 캐시가 남지 않게 한다.

주의: 커밋·푸시는 index.html(잠금 화면)·app.enc.json·sw.js 만 한다. app.src.html 은 절대 올리지 않는다.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import encrypt_app

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent.parent / "downloads" / "장신대_신대원_성경모의고사.html"
OUT = HERE / "app.src.html"          # 평문 — 커밋 금지(.gitignore)
SW = HERE / "sw.js"

# 1) 중립 명칭 — 빌드물의 문자열 → QX 노트 표기
RENAMES = [
    ('<meta name="apple-mobile-web-app-title" content="장신대 성경">',
     '<meta name="apple-mobile-web-app-title" content="QX 노트">'),
    ('<title>장신대 신대원 성경모의고사</title>',
     '<title>QX 노트</title>'),
    ("'<div class=\"brand\"><span class=\"bt\">장신대 신대원</span>",
     "'<div class=\"brand\"><span class=\"bt\">QX 노트</span>"),
    ("위 ‘전체’는 장신대 성경 ' + fmtNum(META.bibleTotal || 0) + '문항만 나오고",
     "위 ‘전체’는 성경 ' + fmtNum(META.bibleTotal || 0) + '문항만 나오고"),
    ("위 ‘전체’는 장신대 문제집·개론에서만 나오고",
     "위 ‘전체’는 문제집·개론에서만 나오고"),
    ("<p class=\"desc\">장신대 신대원 성경시험 실제 비율대로",
     "<p class=\"desc\">실제 시험 비율대로"),
    ("var name = '장신대_성경모의고사_기록_' + backupStamp() + '.json'",
     "var name = 'QX_노트_기록_' + backupStamp() + '.json'"),
]

# 3) 아이폰 화면 고정 — viewport 확대 금지
VIEWPORT_BEFORE = '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
VIEWPORT_AFTER = ('<meta name="viewport" content="width=device-width, initial-scale=1.0, '
                  'maximum-scale=1.0, user-scalable=no, viewport-fit=cover">')

# 2) 검색 차단·홈 화면 앱 머리말 — apple-mobile-web-app-capable 바로 뒤에 넣는다
HEAD_ANCHOR = '<meta name="apple-mobile-web-app-capable" content="yes">'
HEAD_BLOCK = """<meta name="robots" content="noindex, nofollow, noarchive, nosnippet">
<meta name="googlebot" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<link rel="manifest" href="manifest.webmanifest">
<link rel="apple-touch-icon" sizes="180x180" href="icon-180.png">
<link rel="icon" type="image/png" sizes="192x192" href="icon-192.png">
<link rel="icon" type="image/png" sizes="512x512" href="icon-512.png">
"""

# 3) QX 전용 CSS — </style> 앞에 넣는 아이폰 화면 고정 블록
QX_CSS = """  /* ---- QX: 아이폰 화면 고정 ---- */
  html, body{
    overflow-x:hidden;          /* 요구사항: 가로 넘침 차단 */
    overflow-x:clip;            /* hidden 은 body 를 스크롤 상자로 만들어 상단 바(sticky)가 같이 밀린다 → clip 으로 고정 유지 */
    overscroll-behavior-y:contain;
    -webkit-text-size-adjust:100%;
    touch-action:manipulation;
  }
  input, textarea, select{ font-size:16px; }
  textarea.ans.baktext{ font-size:16px; }
  img, svg, video, canvas{ max-width:100%; }
"""

# 4) 서비스워커 등록 — </body> 앞에 넣는다
QX_SW = """<script>
/* QX: 홈 화면 앱(PWA) — 오프라인에서도 열린다 */
if ('serviceWorker' in navigator) {
  window.addEventListener('load', function(){
    navigator.serviceWorker.register('./sw.js').catch(function(){});
  });
}
</script>
"""


def bump_sw() -> str:
    text = SW.read_text(encoding="utf-8")
    m = re.search(r"const CACHE = 'qx-v(\d+)';", text)
    if not m:
        raise SystemExit("[오류] sw.js 에서 CACHE 판을 찾지 못했습니다")
    old = int(m.group(1))
    text = text.replace(m.group(0), f"const CACHE = 'qx-v{old + 1}';", 1)
    SW.write_text(text, encoding="utf-8")
    # 캐시 목록에 암호문이 들어 있는지도 확인
    if "'./app.enc.json'" not in text:
        raise SystemExit("[오류] sw.js 캐시 목록에 './app.enc.json' 이 없습니다")
    return f"qx-v{old} → qx-v{old + 1}"


def main() -> int:
    ap = argparse.ArgumentParser(description="빌드 → app.src.html → app.enc.json (잠근 앱 다시 만들기)")
    ap.add_argument("--password", help="비밀번호 (없으면 .vault_key / QX_NOTE_PASS)")
    ap.add_argument("--verify", action="store_true", help="암호화 뒤 다시 풀어 원본과 비교")
    args = ap.parse_args()

    if not BUILD.exists():
        raise SystemExit(f"[오류] 빌드물이 없습니다: {BUILD}")
    html = BUILD.read_text(encoding="utf-8")

    for a, b in RENAMES:
        if html.count(a) != 1:
            raise SystemExit(f"[오류] 바꿀 문자열을 1곳에서 찾지 못했습니다({html.count(a)}곳): {a[:60]}")
        html = html.replace(a, b)

    if html.count(VIEWPORT_BEFORE) != 1:
        raise SystemExit("[오류] viewport 줄을 찾지 못했습니다")
    html = html.replace(VIEWPORT_BEFORE, VIEWPORT_AFTER, 1)

    if html.count(HEAD_ANCHOR) != 1:
        raise SystemExit("[오류] 머리말을 넣을 자리(apple-mobile-web-app-capable)를 찾지 못했습니다")
    html = html.replace(HEAD_ANCHOR, HEAD_ANCHOR + "\n" + HEAD_BLOCK.rstrip("\n"), 1)

    if "</style>\n</head>" not in html:
        raise SystemExit("[오류] </style></head> 자리를 찾지 못했습니다")
    html = html.replace("</style>\n</head>", QX_CSS + "</style>\n</head>", 1)

    if "</body>\n</html>" not in html:
        raise SystemExit("[오류] </body></html> 자리를 찾지 못했습니다")
    html = html.replace("</body>\n</html>", QX_SW + "</body>\n</html>", 1)

    left = {w: html.count(w) for w in ("장신대", "신대원")}
    if any(left.values()):
        raise SystemExit(f"[오류] 중립 명칭이 덜 바뀌었습니다: {left}")

    OUT.write_text(html, encoding="utf-8")
    print(f"평문 갱신 · {OUT.name} ({OUT.stat().st_size:,} bytes, 커밋 금지)")

    # 7) 잠그기 — index.html(잠금 화면)은 그대로 두고 app.enc.json 만 새로 만든다
    encrypt_app.build(encrypt_app.find_password(args.password), verify=args.verify)

    # 8) 캐시 판 올리기
    print("sw.js 캐시 판:", bump_sw())
    return 0


if __name__ == "__main__":
    sys.exit(main())
