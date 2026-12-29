# -*- coding: utf-8 -*-
"""在灵猫生成的底图上叠加以后的文字，保证中文与邀请码准确无误。"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent.parent
IMG = BASE / "images"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"

BODY = "快来看看你的个人 AI 智能体 Muse 。在加入后的 48 小时内通过“设置”兑现我的邀请码，我们就能分别获得 10 亿个 Muse 词元。"

def font(path, size):
    return ImageFont.truetype(path, size)

def wrap(text, f, max_width, draw):
    # 把数字+量词、英文词组当成整体，避免「10 亿」被拆到两行
    parts = re.split(r"(48 小时|10 亿|AI 智能体|Muse 。)", text)
    tokens = []
    for part in parts:
        if not part:
            continue
        if part in ("48 小时", "10 亿", "AI 智能体", "Muse 。"):
            tokens.append(part)
        else:
            tokens.extend(list(part))
    lines, cur = [], ""
    for tok in tokens:
        trial = cur + tok
        if cur and draw.textlength(trial, font=f) > max_width:
            lines.append(cur)
            cur = tok
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines

def make(bg_name, code, out_name):
    im = Image.open(IMG / bg_name).convert("RGB")
    w, h = im.size
    # 底部暗化，保证文字可读
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    top = int(h * 0.575)
    d.rectangle((0, top, w, h), fill=(4, 8, 24, 120))
    overlay = overlay.filter(ImageFilter.GaussianBlur(2))
    im = Image.alpha_composite(im.convert("RGBA"), overlay)

    x0, x1 = 88, w - 88
    f_body = font(FONT_REG, 50)
    maxw = x1 - x0 - 112
    probe = ImageDraw.Draw(im)
    lines = wrap(BODY, f_body, maxw, probe)
    y0 = int(h * 0.625)
    y = y0 + 96
    y += len(lines) * 74 + 28
    y_code = y
    y += 110
    y_url = y
    y1 = min(h - 90, y_url + 120)

    # 半透明玻璃卡片（按文字高度自适应，避免底部大片空白）
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dc = ImageDraw.Draw(card)
    dc.rounded_rectangle((x0, y0, x1, y1), radius=48,
                         fill=(8, 14, 38, 182), outline=(150, 205, 255, 90), width=3)
    dc.rounded_rectangle((x0 + 6, y0 + 6, x1 - 6, y1 - 6), radius=42,
                         outline=(255, 255, 255, 24), width=2)
    im = Image.alpha_composite(im, card)

    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle((x0 + 56, y0 + 48, x0 + 176, y0 + 56), radius=4,
                           fill=(94, 234, 255, 255))

    y = y0 + 96
    for line in lines:
        draw.text((x0 + 60, y + 2), line, font=f_body, fill=(0, 0, 0, 150))
        draw.text((x0 + 58, y), line, font=f_body, fill=(245, 250, 255, 255))
        y += 74

    y = y_code
    draw.rounded_rectangle((x0 + 56, y - 8, x0 + 62, y + 90), radius=3,
                           fill=(94, 234, 255, 255))
    f_code_label = font(FONT_REG, 54)
    f_code = font(FONT_BOLD, 82)
    draw.text((x0 + 86, y), "邀请码：", font=f_code_label, fill=(190, 220, 245, 255))
    label_w = draw.textlength("邀请码：", font=f_code_label)
    draw.text((x0 + 86 + label_w, y - 16), code, font=f_code, fill=(120, 245, 255, 255))

    f_url = font(FONT_REG, 46)
    url = "https://muse.ai/join"
    draw.text((x0 + 58, y_url), url, font=f_url, fill=(170, 205, 235, 255))
    uw = draw.textlength(url, font=f_url)
    draw.line((x0 + 58, y_url + 56, x0 + 58 + uw, y_url + 56), fill=(120, 180, 220, 160), width=2)

    out = IMG / out_name
    im.convert("RGB").save(out, quality=95)
    print(out.name, im.size, "lines=", len(lines))

if __name__ == "__main__":
    make("muse_bg_7MOIE5.png", "7MOIE5", "Muse邀请码_7MOIE5_9x16.png")
    make("muse_bg_SFOW8E.png", "SFOW8E", "Muse邀请码_SFOW8E_9x16.png")
