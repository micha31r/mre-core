import { useEffect, useRef } from "react";


const PLANE_COUNT = 5;

// The height of a plane over its width.
const TILT = 0.347;

const KEYFRAME_COUNT = 60;

// How long a plane takes to fall to where the next one was.
const RESTING_STEP_MILLISECONDS = 1400;
const LOADING_STEP_MILLISECONDS = 450;

/**
 * Places a plane that has fallen from the top of the sphere, at 0, to the bottom,
 * at 1. The depth keeps the higher planes in front.
 */
function placePlane(fallen: number) {
  const height = 1 - 2 * fallen;
  const top = -50 - (height * 50) / TILT;
  const width = Math.sqrt(1 - height ** 2);

  return {
    transform: `translate3d(0, ${top}%, ${height}px) scale(${width})`,
    opacity: Math.min(1, Math.max(0, 0.6 + 0.5 * height)),
  };
}

type LogoProps = {
  className: string;
  isLoading?: boolean;
};

/**
 * Glass planes that fall through a sphere, faster while something loads.
 */
export function Logo({ className, isLoading = false }: LogoProps) {
  const sphereRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    const planes = Array.from(sphereRef.current?.children ?? []);
    const step = isLoading ? LOADING_STEP_MILLISECONDS : RESTING_STEP_MILLISECONDS;
    const keyframes = Array.from({ length: KEYFRAME_COUNT + 1 }, (_, index) =>
      placePlane(index / KEYFRAME_COUNT),
    );

    const animations = planes.map((plane, index) =>
      plane.animate(keyframes, {
        duration: step * PLANE_COUNT,
        delay: -step * (index + 0.5),
        iterations: Infinity,
      }),
    );

    return () => {
      for (const animation of animations) {
        animation.cancel();
      }
    };
  }, [isLoading]);

  return (
    <div ref={sphereRef} aria-hidden className={`relative transform-3d ${className}`}>
      {Array.from({ length: PLANE_COUNT }, (_, index) => (
        <div
          key={index}
          className="absolute top-1/2 w-full rounded-[50%] bg-linear-to-b from-foreground to-foreground/85 shadow-sm inset-shadow-[0_0_1px] inset-shadow-white/40"
          style={{ aspectRatio: 1 / TILT, ...placePlane((index + 0.5) / PLANE_COUNT) }}
        />
      ))}
    </div>
  );
}
