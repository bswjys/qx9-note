"""QX 노트 앱 아이콘 — 꽉 찬 사각형(풀블리드) 판.

테두리·투명 여백 없이 모서리까지 색이 차 있고, 가운데에 흰 'QX' 를 크게 둔다.
아이폰은 홈 화면에 넣을 때 자기 방식으로 둥글게 잘라 주므로,
아이콘 자체는 정사각형 그대로 두는 편이 가장 선명하다.

    python3 make_icons.py
"""
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
S = 1024
C1 = (43, 74, 181)     # #2b4ab5
C2 = (24, 46, 120)     # #182e78
WHITE = (255, 255, 255)
FONT = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'


def gradient(size):
    small = 256
    g = Image.new('RGB', (small, small))
    px = g.load()
    for y in range(small):
        for x in range(small):
            t = (x + y) / (2 * (small - 1))
            px[x, y] = tuple(round(C1[i] + (C2[i] - C1[i]) * t) for i in range(3))
    return g.resize((size, size), Image.BICUBIC)


def make(size):
    img = gradient(size).convert('RGBA')
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, int(size * 0.46))
    text = 'QX'
    box = d.textbbox((0, 0), text, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    d.text(((size - w) / 2 - box[0], (size - h) / 2 - box[1] - size * 0.02),
           text, font=font, fill=WHITE + (255,))
    # 아래쪽 짧은 밑줄 — 작게 줄여도 '노트' 느낌이 남도록
    bar_w, bar_h = int(size * 0.30), max(2, int(size * 0.045))
    x0 = (size - bar_w) // 2
    y0 = int(size * 0.775)
    d.rounded_rectangle([x0, y0, x0 + bar_w, y0 + bar_h], radius=bar_h // 2,
                        fill=(255, 255, 255, 190))
    return img.convert('RGB')


def main():
    for size, name in ((180, 'icon-180.png'), (192, 'icon-192.png'),
                       (512, 'icon-512.png'), (1024, 'icon-1024.png')):
        make(size).save(os.path.join(HERE, name), 'PNG', optimize=True)
        print('wrote', name)
    # iOS 홈 화면용(애플 규격)은 180 그대로 쓴다
    make(180).save(os.path.join(HERE, 'apple-touch-icon.png'), 'PNG', optimize=True)
    print('wrote apple-touch-icon.png')


if __name__ == '__main__':
    main()
