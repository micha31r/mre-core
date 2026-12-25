import { useEffect, useRef } from "react";


const SLICE_COUNT = 5;

// The height of a slice over its width.
const TILT = 0.347;

const STEP_MILLISECONDS = 1600;
const KEYFRAMES_PER_STEP = 12;

/**
 * Places a slice that has fallen from the top of the sphere, at 0, to the bottom,
 * at 1.
 */
function placeSlice(fallen: number) {
  const height = 1 - 2 * fallen;
  const top = -50 - (height * 50) / TILT;
  const width = Math.sqrt(1 - height ** 2);

  return {
    transform: `translateY(${top}%) scale(${width})`,
    opacity: 0.55 + 0.45 * height,
  };
}

type LogoProps = {
  className: string;
  isAnimated?: boolean;
};

/**
 * Slices that fall through a sphere. Each one only falls to where the next one was
 * and starts again, which looks the same as falling all the way and keeps their
 * order fixed.
 */
export function Logo({ className, isAnimated = false }: LogoProps) {
  const sphereRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const isStill = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (!isAnimated || isStill) {
      return;
    }

    const slices = Array.from(sphereRef.current?.children ?? []);
    const animations = slices.map((slice, index) => {
      // The last slice comes first in the page, so that higher ones cover lower ones.
      const position = SLICE_COUNT - 1 - index;
      const keyframes = Array.from({ length: KEYFRAMES_PER_STEP + 1 }, (_, step) =>
        placeSlice((position + step / KEYFRAMES_PER_STEP) / SLICE_COUNT),
      );

      return slice.animate(keyframes, {
        duration: STEP_MILLISECONDS,
        iterations: Infinity,
      });
    });

    return () => {
      for (const animation of animations) {
        animation.cancel();
      }
    };
  }, [isAnimated]);

  return (
    <div ref={sphereRef} aria-hidden className={`relative ${className}`}>
      {Array.from({ length: SLICE_COUNT }, (_, index) => {
        const position = SLICE_COUNT - 1 - index;

        return (
          <div
            key={index}
            className="absolute top-1/2 w-full rounded-[50%] bg-foreground"
            style={{ aspectRatio: 1 / TILT, ...placeSlice((position + 0.5) / SLICE_COUNT) }}
          />
        );
      })}
    </div>
  );
}
