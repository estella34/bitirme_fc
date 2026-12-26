"""Telefon görüntüsü için renk düzeltme: sarı-yeşil iç mekân ışığını nötrler, siyahları oturtur."""
import cv2, numpy as np
WB = np.array([1.030, .992, .996], np.float32)                 # B, G, R
def egri(x, siyah=.035, beyaz=.945, g=.98, s=.17):
    y = np.clip((x - siyah) / (beyaz - siyah), 0, 1) ** g; return np.clip(y + s * (y - .5) * (1 - (2 * y - 1) ** 2), 0, 1)
_x = np.linspace(0, 1, 4096, dtype=np.float32); _L = (egri(_x) * 255).astype(np.float32)
def duzelt(im, parlak=1.0, doygun=1.05, ondalik=False):
    f = im.astype(np.float32) / 255 * WB * parlak; L = f @ np.array([.114, .587, .299], np.float32); f = L[..., None] + (f - L[..., None]) * doygun
    k = (1 - np.clip(L * 2.2, 0, 1))[..., None]; f = f + k * np.array([.002, .005, .000], np.float32); r = _L[(np.clip(f, 0, 1) * 4095 + .5).astype(np.int32)]
    return r if ondalik else (r + .5).astype(np.uint8)
