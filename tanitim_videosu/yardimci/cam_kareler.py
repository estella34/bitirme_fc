"""Etiket kamerasının ham kaydından (mjpeg + csv dizin) istenen anların karelerini okur."""
import csv, cv2, numpy as np
D = "/Users/emreercin/Desktop/bitirme/var.nosync/video/20261226-013340/"
R = np.array([[float(x) for x in r] for r in list(csv.reader(open(D + "cam1.csv")))[1:]]); F = open(D + "cam1.mjpeg", "rb"); TT = R[:, 0]
def kare(i): F.seek(int(R[i, 1])); return cv2.imdecode(np.frombuffer(F.read(int(R[i, 2])), np.uint8), 1)
def an(t): return int(np.argmin(np.abs(TT - t)))
