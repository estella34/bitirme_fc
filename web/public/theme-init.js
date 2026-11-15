// Temayı ilk boyamadan önce ayarla (yanıp sönmesin): kayıtlı tercih, yoksa sistem.
// Ayrı dosyada durur; sayfanın içerik güvenlik politikası satır içi betiğe izin vermez.
(function () {
  var t = null;
  try {
    t = localStorage.getItem("depogoz-tema");
  } catch (e) {}
  if (t !== "light" && t !== "dark") {
    t = window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }
  document.documentElement.dataset.theme = t;
})();
