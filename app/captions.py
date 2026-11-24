"""Legendas palavra por palavra, desenhadas com Pillow e coladas em cada quadro."""
import re
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import config

STYLES = {
    "classico": {"font": "Montserrat.ttf", "var": "Black", "size": 84, "fill": (255, 255, 255),
                 "active": (255, 222, 0), "stroke": 9, "upper": True, "box": None, "max_words": 3},
    "verde":    {"font": "Montserrat.ttf", "var": "ExtraBold", "size": 80, "fill": (255, 255, 255),
                 "active": (255, 255, 255), "stroke": 8, "upper": True, "box": (35, 200, 90), "max_words": 3},
    "impacto":  {"font": "Anton.ttf", "var": None, "size": 110, "fill": (255, 255, 255),
                 "active": (60, 230, 255), "stroke": 10, "upper": True, "box": None, "max_words": 2},
    "limpo":    {"font": "Poppins-ExtraBold.ttf", "var": None, "size": 70, "fill": (255, 255, 255),
                 "active": (255, 214, 10), "stroke": 0, "upper": False, "box": (0, 0, 0), "max_words": 5,
                 "shadow": True},
}

MAX_W = 940


@lru_cache(maxsize=16)
def _font(name, var, size):
    f = ImageFont.truetype(str(config.FONTS / name), size)
    if var:
        try:
            f.set_variation_by_name(var)
        except Exception:
            pass
    return f


def clean(w):
    w = re.sub(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F\u200D]", "", w).strip()   # a fonte não tem emoji
    w = re.sub(r"^[\"'“”(\[]+|[\"'“”)\],.;:…]+$", "", w)
    return w


def chunk(words, style):
    """words: [{w,s,e}] com tempo relativo ao corte → blocos [{s,e,words:[...]}]."""
    st = STYLES[style]
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        text_len = sum(len(clean(x["w"])) + 1 for x in cur)
        end_sentence = re.search(r"[.!?…,;:]$", w["w"].strip())
        gap = nxt and nxt["s"] - w["e"] > 0.45
        if (len(cur) >= st["max_words"] or text_len > 18 or end_sentence or gap or nxt is None):
            chunks.append(cur); cur = []
    out = []
    for i, c in enumerate(chunks):
        s, e = c[0]["s"], c[-1]["e"]
        if i + 1 < len(chunks):
            nxt_s = chunks[i + 1][0]["s"]
            if nxt_s - e < 0.5:
                e = nxt_s                         # sem piscar entre blocos
        out.append({"s": s, "e": e, "words": c})
    return out


class CaptionRenderer:
    def __init__(self, words, style="classico"):
        self.style = style
        self.st = STYLES[style]
        self.chunks = chunk([w for w in words if clean(w["w"])], style)
        self._cache = {}

    def _layout(self, ci):
        st = self.st
        font = _font(st["font"], st["var"], st["size"])
        texts = [clean(w["w"]) for w in self.chunks[ci]["words"]]
        if st["upper"]:
            texts = [t.upper() for t in texts]
        space = font.getlength(" ")
        lines, line, lw = [], [], 0
        for i, t in enumerate(texts):
            tw = font.getlength(t)
            if line and lw + space + tw > MAX_W:
                lines.append(line); line, lw = [], 0
            line.append((i, t, tw)); lw += (space if len(line) > 1 else 0) + tw
        if line:
            lines.append(line)
        return font, space, lines

    def _image(self, ci, active):
        key = (ci, active)
        if key in self._cache:
            return self._cache[key]
        st = self.st
        font, space, lines = self._layout(ci)
        asc, desc = font.getmetrics()
        lh = int((asc + desc) * 1.02)
        pad = 30
        W = int(max(sum(tw for _, _, tw in l) + space * (len(l) - 1) for l in lines)) + pad * 2
        H = lh * len(lines) + pad * 2
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        y = pad
        for l in lines:
            lw = sum(tw for _, _, tw in l) + space * (len(l) - 1)
            x = (W - lw) / 2
            for i, t, tw in l:
                is_act = i == active
                if st["box"] and is_act and self.style != "limpo":
                    d.rounded_rectangle([x - 14, y + 4, x + tw + 14, y + lh + 2], radius=18, fill=st["box"] + (255,))
                if st.get("shadow"):
                    d.text((x + 4, y + 5), t, font=font, fill=(0, 0, 0, 160))
                d.text((x, y), t, font=font, fill=(st["active"] if is_act else st["fill"]) + (255,),
                       stroke_width=st["stroke"], stroke_fill=(0, 0, 0, 255))
                x += tw + space
            y += lh
        if self.style == "limpo":
            bg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(bg).rounded_rectangle([10, 14, W - 10, H - 10], radius=24, fill=(0, 0, 0, 150))
            img = Image.alpha_composite(bg, img)
        arr = np.array(img)
        self._cache[key] = arr
        return arr

    def frame_overlay(self, t):
        """Devolve (rgba, escala) para o tempo t, ou None."""
        for ci, c in enumerate(self.chunks):
            if c["s"] <= t < c["e"]:
                active = 0
                for i, w in enumerate(c["words"]):
                    if t >= w["s"]:
                        active = i
                img = self._image(ci, active)
                age = t - c["s"]
                scale = 0.82 + 0.18 * min(1.0, age / 0.09)    # "pop" ao aparecer
                return img, scale
        return None


def composite(frame, overlay, cx, cy):
    """Cola o RGBA (com escala) centralizado em (cx, cy) no quadro RGB."""
    img, scale = overlay
    if scale != 1.0:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    h, w = img.shape[:2]
    H, W = frame.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    x1, y1 = x0 + w, y0 + h
    sx0, sy0 = max(0, -x0), max(0, -y0)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0:
        return
    patch = img[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
    a = patch[:, :, 3:4].astype(np.float32) / 255
    region = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = (region * (1 - a) + patch[:, :, :3] * a).astype(np.uint8)
