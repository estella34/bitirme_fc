import { Line } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useMemo, useRef, useState } from "react";
import { type Group, type Mesh, MeshBasicMaterial, MeshStandardMaterial } from "three";
import { robotLive, trailBuf } from "../buffers";
import { BEAM } from "../format";
import { useStore } from "../store";
import { w } from "./coords";

const body = new MeshStandardMaterial({ color: "#2a3646", metalness: 0.3, roughness: 0.55 });
const dark = new MeshStandardMaterial({ color: "#121821", roughness: 0.9 });
const steel = new MeshStandardMaterial({ color: "#8fa2b8", metalness: 0.7, roughness: 0.3 });
const accent = new MeshStandardMaterial({ color: BEAM, emissive: BEAM, emissiveIntensity: 0.25 });
const lens = new MeshStandardMaterial({ color: "#0b0f14", metalness: 0.2, roughness: 0.1 });
const alarm = new MeshStandardMaterial({ color: "#ff4757", emissive: "#ff4757", emissiveIntensity: 0.6 });
const flash = new MeshBasicMaterial({ color: "#fff1dc", transparent: true, opacity: 0, depthWrite: false });

const DEFAULT_CAMERAS = [250, 750, 1250, 1750].map((height_mm, i) => ({ id: `cam${i + 1}`, height_mm, side: "left" as const }));

/**
 * Robot: dört tekerli (direksiyonsuz) şasi, önde LiDAR ve derinlik kamerası, sabit direk ve
 * üzerinde ayarlardaki yüksekliklerde raf kameraları.
 * Robot ekseni: +x ileri, +y sol. three.js'te sol taraf −z'dir.
 */
export function Robot() {
  const group = useRef<Group>(null);
  const ring = useRef<Mesh>(null);
  const beacon = useRef<Mesh>(null);
  const reduced = useMemo(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches, []);
  const configured = useStore((s) => s.twin?.cameras);
  const estop = useStore((s) => !!s.robot?.estop);
  const cameras = configured && configured.length ? configured : DEFAULT_CAMERAS;
  const top = Math.max(1.0, ...cameras.map((c) => c.height_mm / 1000)) + 0.12;

  useFrame(({ clock }, dt) => {
    const g = group.current;
    if (!g) return;
    g.visible = robotLive.seen;
    const [tx, , tz] = w(robotLive.x, robotLive.y, 0);
    const k = reduced ? 1 : 1 - Math.exp(-dt * 14);
    g.position.x += (tx - g.position.x) * k;
    g.position.z += (tz - g.position.z) * k;
    let dy = robotLive.yaw - g.rotation.y;
    dy = Math.atan2(Math.sin(dy), Math.cos(dy));
    g.rotation.y += dy * k;
    if (ring.current && !reduced) ring.current.rotation.y += dt * 9;
    if (beacon.current) beacon.current.visible = !reduced && Math.floor(clock.elapsedTime * 3) % 2 === 0;
    const age = performance.now() - robotLive.flashAt;
    flash.opacity = age < 450 ? 0.32 * (1 - age / 450) : 0;
  });

  return (
    <group ref={group}>
      {/* şasi */}
      <mesh material={body} position={[0, 0.2, 0]}>
        <boxGeometry args={[0.66, 0.22, 0.46]} />
      </mesh>
      <mesh material={estop ? alarm : accent} position={[0, 0.2, 0.232]}>
        <boxGeometry args={[0.66, 0.035, 0.005]} />
      </mesh>
      <mesh material={estop ? alarm : accent} position={[0, 0.2, -0.232]}>
        <boxGeometry args={[0.66, 0.035, 0.005]} />
      </mesh>
      {[-0.22, 0.22].map((x) =>
        [-0.27, 0.27].map((z) => (
          <mesh key={`${x}${z}`} material={dark} position={[x, 0.09, z]} rotation-x={Math.PI / 2}>
            <cylinderGeometry args={[0.09, 0.09, 0.07, 20]} />
          </mesh>
        )),
      )}
      {/* LiDAR (önde) */}
      <mesh material={dark} position={[0.25, 0.35, 0]}>
        <cylinderGeometry args={[0.045, 0.05, 0.08, 24]} />
      </mesh>
      <mesh ref={ring} material={accent} position={[0.25, 0.4, 0]}>
        <cylinderGeometry args={[0.04, 0.04, 0.012, 6]} />
      </mesh>
      {/* derinlik kamerası (ön yüzde) */}
      <mesh material={lens} position={[0.332, 0.24, 0]}>
        <boxGeometry args={[0.012, 0.03, 0.1]} />
      </mesh>
      {/* yön oku */}
      <mesh material={accent} position={[0.48, 0.02, 0]} rotation-z={-Math.PI / 2}>
        <coneGeometry args={[0.07, 0.16, 3]} />
      </mesh>
      {/* direk */}
      <mesh material={steel} position={[-0.12, (top + 0.31) / 2, 0]}>
        <boxGeometry args={[0.05, top - 0.31, 0.05]} />
      </mesh>
      {estop && (
        <mesh ref={beacon} material={alarm} position={[-0.12, top + 0.05, 0]}>
          <sphereGeometry args={[0.05, 12, 8]} />
        </mesh>
      )}
      {/* raf kameraları: ayarlardaki yükseklik ve yönde */}
      {cameras.map((c) => {
        const side = c.side === "right" ? 1 : c.side === "left" ? -1 : 0;
        const y = Math.max(0.36, c.height_mm / 1000);
        return (
          <group key={c.id} position={[-0.12, y, 0]}>
            <mesh material={body} position={side ? [0, 0, side * 0.05] : [0.05, 0, 0]}>
              <boxGeometry args={side ? [0.09, 0.06, 0.06] : [0.06, 0.06, 0.09]} />
            </mesh>
            <mesh
              material={lens}
              position={side ? [0, 0, side * 0.085] : [0.085, 0, 0]}
              rotation-x={side ? Math.PI / 2 : 0}
              rotation-z={side ? 0 : Math.PI / 2}
            >
              <cylinderGeometry args={[0.018, 0.018, 0.02, 16]} />
            </mesh>
            {/* çekim anı: rafa doğru açılan görüş konisi */}
            {side !== 0 && (
              <mesh material={flash} position={[0, 0, side * 0.6]} rotation-x={(side * -Math.PI) / 2}>
                <coneGeometry args={[0.34, 1.0, 4, 1, true]} />
              </mesh>
            )}
          </group>
        );
      })}
    </group>
  );
}

/** Robotun geçtiği yol (zeminde ince turuncu iz). */
export function Trail({ visible }: { visible: boolean }) {
  const [version, setVersion] = useState(trailBuf.version);
  const last = useRef(0);
  useFrame(({ clock }) => {
    if (trailBuf.version !== version && clock.elapsedTime - last.current > 0.25) {
      last.current = clock.elapsedTime;
      setVersion(trailBuf.version);
    }
  });
  // trailBuf değişken bir tampon; `version` değişince yeniden okunur.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const points = useMemo(() => trailBuf.points.map(([x, y]) => w(x, y, 0.015)), [version]);
  if (!visible || points.length < 2) return null;
  return <Line points={points} color={BEAM} lineWidth={2} transparent opacity={0.55} />;
}
