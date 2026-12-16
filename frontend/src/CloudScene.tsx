import { Canvas } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import { gsap } from "gsap";
import { usePrefersReducedMotion } from "./motion";
import * as THREE from "three";

function CloudCore() {
  const group = useRef<THREE.Group>(null);
  const points = useMemo(() => {
    const values = new Float32Array(360 * 3);
    for (let i = 0; i < 360; i++) {
      const radius = 1.2 + Math.random() * 1.7;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      values[i * 3] = radius * Math.sin(phi) * Math.cos(theta);
      values[i * 3 + 1] = radius * Math.cos(phi) * 0.62;
      values[i * 3 + 2] = radius * Math.sin(phi) * Math.sin(theta);
    }
    return values;
  }, []);
  useLayoutEffect(() => {
    const cloud = group.current;
    if (!cloud) return;
    const context = gsap.context(() => {
      gsap.to(cloud.rotation, { y: Math.PI * 2, duration: 72, ease: "none", repeat: -1 });
      gsap.to(cloud.rotation, { x: 0.07, duration: 4, ease: "sine.inOut", repeat: -1, yoyo: true });
    }, group);
    return () => context.revert();
  }, []);
  return (
    <group ref={group}>
      <mesh position={[-0.55, 0, 0]}><sphereGeometry args={[0.8, 32, 32]} /><meshStandardMaterial color="#1c7cf2" roughness={0.28} metalness={0.35} transparent opacity={0.72} /></mesh>
      <mesh position={[0.22, 0.2, 0.05]}><sphereGeometry args={[1.03, 32, 32]} /><meshStandardMaterial color="#664cf4" roughness={0.3} metalness={0.3} transparent opacity={0.68} /></mesh>
      <mesh position={[0.92, -0.08, -0.04]}><sphereGeometry args={[0.69, 32, 32]} /><meshStandardMaterial color="#18c8e8" roughness={0.25} metalness={0.3} transparent opacity={0.66} /></mesh>
      <points>
        <bufferGeometry><bufferAttribute attach="attributes-position" args={[points, 3]} /></bufferGeometry>
        <pointsMaterial color="#b9f4ff" size={0.025} transparent opacity={0.8} sizeAttenuation />
      </points>
      {[[-1.65, 0.85, 0], [1.7, 0.6, 0.1], [0.2, -1.2, 0.4]].map((p, i) =>
        <mesh key={i} position={p as [number, number, number]}>
          <sphereGeometry args={[0.055, 16, 16]} />
          <meshBasicMaterial color={i === 1 ? "#bc8cff" : "#66f4ff"} />
        </mesh>
      )}
    </group>
  );
}

export default function CloudScene() {
  const reduced = usePrefersReducedMotion();
  const supported = typeof window !== "undefined" && "WebGLRenderingContext" in window;
  if (reduced || !supported) return <div className="cloud-fallback" aria-label="Cloud infrastructure illustration"><span /><span /><span /></div>;
  return <div className="cloud-scene" aria-hidden="true">
    <Canvas dpr={[1, 1.5]} camera={{ position: [0, 0, 5.4], fov: 42 }}>
      <ambientLight intensity={1.35} />
      <pointLight position={[2, 2, 3]} intensity={18} color="#66efff" />
      <pointLight position={[-3, -1, 2]} intensity={12} color="#8367ff" />
      <CloudCore />
    </Canvas>
  </div>;
}
