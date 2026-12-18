"""PNG for the platform preview. Every tile is a decoded payload bit."""
from io import BytesIO
from pathlib import Path
import math

from PIL import Image, ImageDraw, ImageFont


def bit_chart(bits, reference, report):
    n = len(bits)
    has_ref = reference is not None
    face = next((f for f in ("C:/Windows/Fonts/msyh.ttc",
                             "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                             "/System/Library/Fonts/PingFang.ttc") if Path(f).is_file()), None)
    navy, teal, light, coral = "#123247", "#007864", "#CCE3E4", "#D54729"
    cols = min(n, 32 if n <= 320 else 64 if n <= 1600 else 128)
    rows = math.ceil(n / cols)
    step = min(31, 1024 // cols)
    bottom = 197 + step*rows
    comparison = report.get("comparison")
    canvas = Image.new("RGB", (1120, bottom+100+(168 if comparison else 0)), "#F6FAFA")
    draw = ImageDraw.Draw(canvas)

    def text(x, y, cn, en, size, color=navy):
        font = ImageFont.truetype(face, size) if face else ImageFont.load_default(size=size)
        draw.text((x, y), cn if face else en, font=font, fill=color)

    draw.rectangle((0, 0, 1120, 124), fill=navy)
    text(48, 18, "QIM   /   水印读取", "QIM   /   Decoded watermark", 23, "#9EE3D3")
    summary = (f"{report['errors']} / {n} 位错误" if has_ref else f"已读取 {n} 位")
    english = f"{report['errors']} / {n} errors" if has_ref else f"{n} bits decoded"
    text(48, 55, summary, english, 36, "white")
    score = f"BER   {report['ber']:.2%}" if has_ref else "BER   —"
    text(754, 55, score, score, 34, "white")
    text(48, 142, f"每格一位，按行读取 · 每行 {cols} 位", f"Read by row  /  {cols} bits per row", 22)
    for j, (label, color) in enumerate([("0", light), ("1", teal), ("错误", coral)][:3 if has_ref else 2]):
        x = 774 + 94*j
        draw.rectangle((x, 148, x+19, 167), fill=color)
        text(x+28, 141, label, "Error" if j == 2 else label, 21)
    for i, bit in enumerate(bits):
        y, x = divmod(i, cols)
        x, y = 48 + step*x, 197 + step*y
        color = coral if has_ref and bit != reference[i] else (teal if bit else light)
        draw.rectangle((x, y, x+step-2, y+step-2), fill=color)
    details = f"k   {report['k']:.2f}      L   {report['estimated_factor']:.2f}"
    if report.get("snr_db") is not None:
        details += f"      SNR   {report['snr_db']:.2f} dB"
    text(48, bottom+30, details, details, 23)
    caption = report["attack"]
    text(860, bottom+30, f"处理   {caption}", f"Test   {caption}", 22)
    if comparison:
        draw.line((48, bottom+80, 1072, bottom+80), fill=light, width=2)
        text(48, bottom+95, "同一音频的误码率 · 越低越好（上图为默认方案）",
             "Bit error rate / lower is better (default shown above)", 22)
        for index, (label, data) in enumerate([("默认方案", report), (comparison["method"], comparison)]):
            y = bottom + 148 + 48 * index
            text(48, y-7, label, "Alternative" if index else "Default", 22)
            draw.rectangle((300, y, 859, y+17), fill=light)
            width = round(560 * data["ber"])
            if width:
                draw.rectangle((300, y, 299+width, y+17), fill=teal if index else navy)
            text(885, y-8, f"{data['ber']:.2%} · {data['errors']} 位",
                 f"{data['ber']:.2%} / {data['errors']}", 21)
    out = BytesIO()
    canvas.save(out, format="PNG")
    return out.getvalue()
