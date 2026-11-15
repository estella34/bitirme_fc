"""Robot çalışma zamanı: sürüş, LiDAR, derinlik kamerası, oyun kolu, kameralar ve görevler.

Katmanlar:
  kinematics   skid-steer hız karışımı ve konum bütünlemesi (saf matematik, donanımsız)
  protocol     Jetson ↔ Arduino sürüş kartı seri protokolü
  drive        sürüş kartı sürücüsü (gerçek: seri port, sanal: simülasyon dünyası)
  lidar/       2B LiDAR sürücüleri (Hokuyo SCIP 2.0, RPLIDAR, sanal)
  depth        Intel RealSense derinlik kamerası (gerçek ve sanal)
  gamepad      Jetson'a bağlı oyun kolu (Linux evdev)
  cameras/     kamera merkezi: Raspberry Pi düğümleri, Jetson CSI, sanal kameralar
  safety       engel koruması
  world        simülasyon dünyası (sanal depo, sanal robot fiziği, sanal koliler)
  missions     görevler: elle tarama, koridor taraması, tam tur
  runtime      hepsini 20 Hz'lik denetim döngüsünde birleştiren çalışma zamanı

Her donanımın bir gerçek sürücüsü, bir de simülasyonu vardır; üst katmanlar hangisiyle
çalıştığını bilmez. Böylece bütün yığın donanım yokken de uçtan uca çalışır ve test edilir.
"""
