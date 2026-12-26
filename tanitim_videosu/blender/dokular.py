"""Plaka ve koli etiketi resimleri (gerçek QR kodlarıyla). OpenCV + Pillow ister."""
import cv2, numpy as np, os
from PIL import Image, ImageDraw, ImageFont
V = "/Users/emreercin/Desktop/bitirme/var.nosync/tanitim/veri/"
DIN = "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf"; DINC = "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf"

def plaka():
    W, H = 2000, 402; im = Image.new("RGB", (W, H), (12, 12, 14)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, W - 9, H - 9), 34, fill=(236, 237, 240)); d.rounded_rectangle((22, 22, W - 23, H - 23), 26, outline=(14, 14, 16), width=12, fill=(236, 237, 240))
    d.rounded_rectangle((34, 34, 190, H - 35), 14, fill=(20, 58, 150)); f = ImageFont.truetype(DIN, 84); d.text((112, H - 88), "TR", font=f, fill="white", anchor="mm")
    f = ImageFont.truetype(DIN, 392); x = 250
    for s, bos in (("34", 58), ("FÇ", 58), ("1911", 0)):
        d.text((x, H / 2 + 2), s, font=f, fill=(16, 16, 18), anchor="lm"); x += d.textlength(s, font=f) + bos
    print("plaka yazı sonu", x, "/", W); im.save(V + "plaka.png")

def etiket(kod):
    q = cv2.QRCodeEncoder_create().encode(kod); q = cv2.resize(q, (720, 720), interpolation=cv2.INTER_NEAREST)
    im = Image.new("RGB", (800, 1000), (244, 243, 239)); d = ImageDraw.Draw(im)
    d.text((400, 100), kod, font=ImageFont.truetype(DIN, 130), fill=(15, 15, 16), anchor="mm"); im.paste(Image.fromarray(q), (40, 200)); d.rectangle((3, 3, 796, 996), outline=(205, 203, 196), width=4)
    im.resize((400, 500), Image.LANCZOS).save(V + f"etiket_{kod}.png")

plaka()
for i in range(1, 41): etiket(f"KL-{i}")
