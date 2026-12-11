#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""QX 노트 — app.src.html(평문 앱 전체)을 AES-256-GCM으로 잠가 app.enc.json을 만든다.

비서실(work/pickle-office/encrypt_data.py)과 같은 사양이다.
    PBKDF2-HMAC-SHA256 (iterations = 300000, salt = 16바이트 랜덤)
      → 256-bit AES-GCM 키
    AES-256-GCM (iv = 12바이트 랜덤, tag = 128bit)
      → ct (암호문 + 인증 태그)

암호화 전에 gzip으로 한 번 묶는다(5MB → 약 0.85MB). 브라우저는 복호화한 바이트를
DecompressionStream('gzip')으로 풀어서 화면에 붙인다.

출력 형식 (app.enc.json):
    {"v":1,"alg":"AES-256-GCM","kdf":"PBKDF2-SHA256","iter":300000,
     "z":"gzip","salt":"<b64>","iv":"<b64>","ct":"<b64>"}

비밀번호를 찾는 순서:
    1) --password 인자
    2) QX_NOTE_PASS 환경변수
    3) 같은 폴더의 .vault_key 파일 (한 줄, .gitignore 등록 — 커밋되지 않음)

사용 예:
    python3 encrypt_app.py               # .vault_key의 비밀번호로 암호화
    python3 encrypt_app.py --verify      # 암호화 후 다시 풀어 원본과 바이트 비교
    python3 encrypt_app.py --noversion   # app.enc.json만 만들고 index.html은 두기
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import os
import secrets
import sys
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

HERE = Path(__file__).resolve().parent
SRC = HERE / "app.src.html"
OUT = HERE / "app.enc.json"
KEYFILE = HERE / ".vault_key"

ITERATIONS = 300_000
SALT_BYTES = 16
IV_BYTES = 12


def b64e(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def b64d(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


def find_password(cli_password: str | None) -> str:
    if cli_password:
        return cli_password
    env = os.environ.get("QX_NOTE_PASS")
    if env:
        return env
    if KEYFILE.exists():
        value = KEYFILE.read_text(encoding="utf-8").strip()
        if value:
            return value
    sys.exit(
        "비밀번호를 찾지 못했어요. --password, QX_NOTE_PASS, "
        f"또는 {KEYFILE.name} 파일에 넣어 주세요."
    )


def derive_key(password: str, salt: bytes, iterations: int = ITERATIONS) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations)
    return kdf.derive(password.encode("utf-8"))


def encrypt(raw: bytes, password: str) -> dict:
    salt = secrets.token_bytes(SALT_BYTES)
    iv = secrets.token_bytes(IV_BYTES)
    key = derive_key(password, salt)
    ct = AESGCM(key).encrypt(iv, raw, None)
    return {
        "v": 1,
        "alg": "AES-256-GCM",
        "kdf": "PBKDF2-SHA256",
        "iter": ITERATIONS,
        "z": "gzip",
        "salt": b64e(salt),
        "iv": b64e(iv),
        "ct": b64e(ct),
    }


def decrypt(envelope: dict, password: str) -> bytes:
    key = derive_key(password, b64d(envelope["salt"]), int(envelope.get("iter", ITERATIONS)))
    return AESGCM(key).decrypt(b64d(envelope["iv"]), b64d(envelope["ct"]), None)


def build(password: str, verify: bool = False) -> dict:
    if not SRC.exists():
        sys.exit(f"평문 앱이 없어요: {SRC.name} (sync_app.py 로 먼저 만들어 주세요)")

    raw = SRC.read_bytes()
    text = raw.decode("utf-8")
    # 깨진 빌드물을 잠가 배포하지 않도록 최소 확인
    for must in ("<html", "id=\"app\"", "var P =", "})();"):
        if must not in text:
            sys.exit(f"평문 앱이 온전해 보이지 않아요('{must}' 없음): {SRC.name}")

    packed = gzip.compress(raw, compresslevel=9, mtime=0)
    envelope = encrypt(packed, password)
    envelope["builtAt"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    envelope["bytes"] = len(raw)
    envelope["sha256"] = hashlib.sha256(raw).hexdigest()
    OUT.write_text(json.dumps(envelope, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if verify:
        back = decrypt(json.loads(OUT.read_text(encoding="utf-8")), password)
        plain = gzip.decompress(back)
        if plain != raw:
            sys.exit("검증 실패: 복호화 결과가 app.src.html과 달라요.")
        print("검증 OK — 복호화·압축 해제 결과가 app.src.html과 바이트까지 같아요.")

    size = OUT.stat().st_size
    print(f"암호화 완료: {OUT.name} ({size:,} bytes · 평문 {len(raw):,} → gzip {len(packed):,} → b64 {size:,})")
    return envelope


def main() -> int:
    ap = argparse.ArgumentParser(description="app.src.html → app.enc.json (AES-256-GCM + gzip)")
    ap.add_argument("--password", help="비밀번호 (없으면 .vault_key / QX_NOTE_PASS)")
    ap.add_argument("--verify", action="store_true", help="암호화 뒤 다시 풀어 원본과 비교")
    args = ap.parse_args()
    build(find_password(args.password), verify=args.verify)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
