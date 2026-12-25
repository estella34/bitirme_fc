import { Suspense, lazy, useEffect } from "react";
import { Overlay } from "./components/Overlay";
import { SceneBoundary } from "./components/SceneBoundary";
import { SceneLabels } from "./components/SceneLabels";
import { SidePanel } from "./components/SidePanel";
import { CameraPage } from "./pages/CameraPage";
import { CekimPage } from "./pages/CekimPage";
import { DecodePage } from "./pages/DecodePage";
import { DevicesPage } from "./pages/DevicesPage";
import { DrivePage } from "./pages/DrivePage";
import { HaritalamaPage } from "./pages/HaritalamaPage";
import { LoginPage } from "./pages/LoginPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ReviewPage } from "./pages/ReviewPage";
import { RobotPage } from "./pages/RobotPage";
import { ScansPage } from "./pages/ScansPage";
import { StockPage } from "./pages/StockPage";
import { SettingsPage } from "./pages/settings/SettingsPage";
import { Shell } from "./shell/Shell";
import { useStore } from "./store";
import { Toasts } from "./ui";

// 3B sahne (three.js) ayrı paket: diğer sayfalar hızlı açılsın.
const Scene = lazy(() => import("./three/Scene").then((m) => ({ default: m.Scene })));

export function App() {
  const boot = useStore((s) => s.boot);
  const auth = useStore((s) => s.auth);
  const page = useStore((s) => s.route.page);

  useEffect(() => {
    boot();
  }, [boot]);

  if (auth !== "ready") {
    return (
      <>
        <LoginPage />
        <Toasts />
      </>
    );
  }

  return (
    <>
      <Shell>
        {page === "genel" && <OverviewPage />}
        {page === "ikiz" && <TwinPage />}
        {page === "surus" && <DrivePage />}
        {page === "haritalama" && <HaritalamaPage />}
        {page === "taramalar" && <ScansPage />}
        {page === "inceleme" && <ReviewPage />}
        {page === "envanter" && <StockPage />}
        {page === "kameralar" && <CameraPage />}
        {page === "cihazlar" && <DevicesPage />}
        {page === "robot" && <RobotPage />}
        {page === "ayarlar" && <SettingsPage />}
        {page === "okuma" && <DecodePage />}
        {page === "cekim" && <CekimPage />}
      </Shell>
      <Toasts />
    </>
  );
}

function TwinPage() {
  const hasTwin = useStore((s) => s.twin != null);
  return (
    <div className="twin">
      <div className="stage">
        {hasTwin ? (
          <SceneBoundary>
            <Suspense fallback={<p className="stage-msg">3B sahne yükleniyor…</p>}>
              <Scene />
            </Suspense>
          </SceneBoundary>
        ) : (
          <p className="stage-msg">Depo verisi bekleniyor…</p>
        )}
        {hasTwin && <SceneLabels />}
        {hasTwin && <Overlay />}
      </div>
      <SidePanel />
    </div>
  );
}
