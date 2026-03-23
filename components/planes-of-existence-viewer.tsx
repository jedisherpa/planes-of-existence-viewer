"use client";

import { Suspense, startTransition, useEffect, useRef, useState, type MutableRefObject } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Html, OrbitControls, Sparkles, Stars, useGLTF } from "@react-three/drei";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import * as THREE from "three";

type Vec3Tuple = [number, number, number];

type FocusArea = {
  id: string;
  label: string;
  hint: string;
  description: string;
  nodeName: string;
  distanceMultiplier: number;
  cameraOffset?: Vec3Tuple;
  targetOffset?: Vec3Tuple;
};

const FOCUS_AREAS: FocusArea[] = [
  {
    id: "whole",
    label: "Whole stack",
    hint: "All layers",
    description:
      "The full vertical cosmology with the gold stair, orbital rings, left-side orrery, and eclipse crown above the causal sphere.",
    nodeName: "PlanesOfExistenceRoot",
    distanceMultiplier: 2.28,
    cameraOffset: [0.72, -0.3, 1.16],
    targetOffset: [0.18, -0.04, -3.2]
  },
  {
    id: "gross",
    label: "Gross plane",
    hint: "Dome and landscape",
    description:
      "The bottom geodesic dome, warm terrain, river band, sunrise glow, and the mechanical gold ring anchoring the composition.",
    nodeName: "GrossPlane",
    distanceMultiplier: 1.08,
    cameraOffset: [0.92, -0.34, 0.74],
    targetOffset: [0.18, -0.08, 0.3]
  },
  {
    id: "subtle",
    label: "Subtle plane",
    hint: "Purple sphere",
    description:
      "The luminous violet sphere surrounded by crystal shards and internal energy rings, with the staircase threading upward through it.",
    nodeName: "SubtlePlane",
    distanceMultiplier: 1.04,
    cameraOffset: [0.82, -0.54, 0.78],
    targetOffset: [0.46, -0.22, 0.1]
  },
  {
    id: "causal",
    label: "Causal plane",
    hint: "Glass sphere",
    description:
      "The upper transparent chamber with faint sacred geometry, light tori, and a cleaner, more spacious aura than the lower layers.",
    nodeName: "CausalPlane",
    distanceMultiplier: 1.08,
    cameraOffset: [0.62, -0.18, 1.08],
    targetOffset: [0.12, -0.02, 0.6]
  },
  {
    id: "apex",
    label: "Council 12",
    hint: "Eclipse crown",
    description:
      "The eclipse disc, glowing corona, square frame, and geometry halo that cap the stack and create the spiritual apex of the scene.",
    nodeName: "ApexCouncil12",
    distanceMultiplier: 0.94,
    cameraOffset: [0.54, -0.08, 1.02],
    targetOffset: [0.16, 0.0, 0.34]
  },
  {
    id: "orrery",
    label: "Orrery",
    hint: "Left-side mechanism",
    description:
      "The off-axis brass armillary and orbital rings that help the scene feel like an esoteric cosmological instrument.",
    nodeName: "OrreryMechanism",
    distanceMultiplier: 1.02,
    cameraOffset: [0.94, -0.72, 0.58],
    targetOffset: [-0.8, -0.06, -0.28]
  },
  {
    id: "stairs",
    label: "Staircase",
    hint: "Ascending path",
    description:
      "A glowing gold ascent connecting all planes, including the small robed silhouettes used as scale markers through the stack.",
    nodeName: "GoldenStaircase",
    distanceMultiplier: 1.14,
    cameraOffset: [1.02, -0.42, 0.88],
    targetOffset: [0.82, -0.08, -0.4]
  }
];

function LoadingState() {
  return (
    <Html center>
      <div className="loading-badge">Summoning the scene...</div>
    </Html>
  );
}

function Atmosphere() {
  return (
    <>
      <Stars radius={120} depth={50} count={5000} factor={4} saturation={0} fade speed={0.6} />
      <Sparkles count={40} scale={[22, 36, 22]} size={3.4} speed={0.16} opacity={0.45} color="#fff7dd" />
      <Sparkles count={34} scale={[18, 22, 18]} size={3.2} speed={0.2} opacity={0.35} color="#9f72ff" />
      <ambientLight intensity={0.8} color="#94a7ff" />
      <directionalLight position={[9, 14, 12]} intensity={2.4} color="#ffe5ab" />
      <directionalLight position={[-14, -4, 8]} intensity={1.6} color="#9f72ff" />
      <pointLight position={[0, -8, 8]} intensity={120} distance={40} decay={2} color="#f7b74c" />
      <pointLight position={[0, 18, 22]} intensity={90} distance={42} decay={2} color="#fff6ce" />
    </>
  );
}

function CameraRig({
  selectedArea,
  sceneRoot,
  controlsRef
}: {
  selectedArea: FocusArea;
  sceneRoot: THREE.Object3D | null;
  controlsRef: MutableRefObject<OrbitControlsImpl | null>;
}) {
  const { camera } = useThree();
  const desiredPosition = useRef(new THREE.Vector3(15, 11, 26));
  const desiredTarget = useRef(new THREE.Vector3(0, 11, 0));

  useEffect(() => {
    if (!sceneRoot) {
      return;
    }

    const node = sceneRoot.getObjectByName(selectedArea.nodeName) ?? sceneRoot;
    const bounds = new THREE.Box3().setFromObject(node);
    const center = bounds.getCenter(new THREE.Vector3());
    const sphere = bounds.getBoundingSphere(new THREE.Sphere());
    const verticalFov = THREE.MathUtils.degToRad((camera as THREE.PerspectiveCamera).fov);
    const target = center.clone().add(new THREE.Vector3(...(selectedArea.targetOffset ?? [0, 0, 0])));
    const distance = Math.max(
      8,
      (sphere.radius / Math.sin(verticalFov * 0.5)) * selectedArea.distanceMultiplier
    );
    const offset = new THREE.Vector3(...(selectedArea.cameraOffset ?? [0.4, -0.08, 1.28]))
      .normalize()
      .multiplyScalar(distance);

    desiredTarget.current.copy(target);
    desiredPosition.current.copy(target.clone().add(offset));
  }, [camera, sceneRoot, selectedArea]);

  useFrame((_, delta) => {
    const ease = 1 - Math.exp(-delta * 2.3);
    camera.position.lerp(desiredPosition.current, ease);

    if (controlsRef.current) {
      controlsRef.current.target.lerp(desiredTarget.current, ease);
      controlsRef.current.update();
    } else {
      camera.lookAt(desiredTarget.current);
    }
  });

  return null;
}

function PlanesAsset({
  onReady
}: {
  onReady: (object: THREE.Object3D) => void;
}) {
  const { scene } = useGLTF("/models/planes-of-existence.glb");
  const rigRef = useRef<THREE.Group>(null);

  useEffect(() => {
    if (rigRef.current) {
      onReady(rigRef.current);
    }
  }, [onReady, scene]);

  useFrame((state, delta) => {
    if (!rigRef.current) {
      return;
    }

    rigRef.current.rotation.y += delta * 0.09;
    rigRef.current.rotation.z = Math.sin(state.clock.getElapsedTime() * 0.72) * 0.026;
  });

  return (
    <group ref={rigRef} position={[1.08, -2.5, -0.16]} scale={0.76}>
      <primitive object={scene} />
    </group>
  );
}

useGLTF.preload("/models/planes-of-existence.glb");

export function PlanesOfExistenceViewer() {
  const [selectedId, setSelectedId] = useState("whole");
  const [sceneRoot, setSceneRoot] = useState<THREE.Object3D | null>(null);
  const controlsRef = useRef<OrbitControlsImpl>(null);

  const selectedArea =
    FOCUS_AREAS.find((area) => area.id === selectedId) ?? FOCUS_AREAS[0];

  return (
    <main className="planes-page">
      <div className="planes-shell">
        <section className="viewer-stage">
          <div className="viewer-canvas">
            <Canvas camera={{ position: [16, -5, 34], fov: 30 }}>
              <color attach="background" args={["#050817"]} />
              <fog attach="fog" args={["#050817", 30, 72]} />
              <Suspense fallback={<LoadingState />}>
                <Atmosphere />
                <PlanesAsset onReady={setSceneRoot} />
                <CameraRig selectedArea={selectedArea} sceneRoot={sceneRoot} controlsRef={controlsRef} />
              </Suspense>
              <OrbitControls
                ref={controlsRef}
                enableDamping
                dampingFactor={0.08}
                minDistance={8}
                maxDistance={72}
              />
            </Canvas>
          </div>

          <div className="viewer-hud">
            <div className="viewer-title">
              <span className="eyebrow">Standalone Viewer</span>
              <h1>Planes of Existence</h1>
              <p>
                A separate React Three Fiber viewer and Blender-built scene for the layered cosmology reference you
                sent over.
              </p>
              <div className="viewer-badges">
                <span>New project</span>
                <span>GLB exported from Blender</span>
                <span>Focusable layer groups</span>
                <span>Review-tuned cameras</span>
              </div>
            </div>

            <div className="viewer-footnote">
              <span>Drag to orbit. Scroll to zoom. Use the focus chips to jump to a layer.</span>
              <span>Procedural interpretation based on the provided reference image and brief.</span>
            </div>
          </div>
        </section>

        <aside className="control-panel">
          <section className="panel-card">
            <h2>Focus Points</h2>
            <p>
              I split the composition into named 3D groups so you can inspect the structure without touching the old
              visualizer.
            </p>

            <div className="focus-grid">
              {FOCUS_AREAS.map((area) => (
                <button
                  key={area.id}
                  type="button"
                  className={`focus-chip${area.id === selectedId ? " active" : ""}`}
                  onClick={() => {
                    startTransition(() => {
                      setSelectedId(area.id);
                    });
                  }}
                >
                  <strong>{area.label}</strong>
                  <span>{area.hint}</span>
                </button>
              ))}
            </div>

            <div className="focus-summary">
              <h3>{selectedArea.label}</h3>
              <p>{selectedArea.description}</p>
            </div>
          </section>

          <section className="panel-card">
            <h2>Reference</h2>
            <p>The viewer stays side-by-side with the original image so you can compare the silhouette and layer logic.</p>

            <div className="reference-frame">
              <img
                src="/assets/planes-of-existence-reference.png"
                alt="Reference image for the Planes of Existence artwork"
              />
            </div>

            <p className="reference-caption">
              The geometry is intentionally clean and inspectable first, with the warm gross layer, purple subtle layer,
              clear causal chamber, eclipse crown, and left-side armillary all broken into separate nodes.
            </p>
          </section>

          <section className="panel-card">
            <h2>Layer Guide</h2>
            <p>The scene is organized to make future refinement straightforward if we want to push it closer to the painting.</p>

            <div className="legend-list">
              <div className="legend-item">
                <strong>Gross plane</strong>
                <span>Gold mechanics, geodesic dome, terrain relief, river band, and sunrise core.</span>
              </div>
              <div className="legend-item">
                <strong>Subtle plane</strong>
                <span>Purple radiance, crystal shards, and energy rings concentrated around the center stack.</span>
              </div>
              <div className="legend-item">
                <strong>Causal plane</strong>
                <span>Translucent glass volume with thin sacred geometry and cleaner negative space.</span>
              </div>
              <div className="legend-item">
                <strong>Council 12 apex</strong>
                <span>Eclipse disc, corona halo, luminous frame, and orbiting geometry above the main stack.</span>
              </div>
            </div>
          </section>
        </aside>
      </div>
    </main>
  );
}
