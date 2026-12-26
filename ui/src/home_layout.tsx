import { Button } from "@heroui/react";
import { useEffect, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";

import { Logo } from "./logo";


type HomeLayoutProps = {
  appName: string;
  onLogIn: () => void;
  title: ReactNode;
  description: string;

  // The main buttons, at the top and again at the end.
  actions: ReactNode;
  demo: ReactNode;
  featuresTitle: string;

  // One HomeFeature after another.
  features: ReactNode;
  closing: string;

  // Links, such as to the privacy policy.
  footer?: ReactNode;
};

/**
 * The page that visitors see before the login screen.
 */
export function HomeLayout({
  appName,
  onLogIn,
  title,
  description,
  actions,
  demo,
  featuresTitle,
  features,
  closing,
  footer,
}: HomeLayoutProps) {
  return (
    <>
      <header className="sticky top-0 z-10 bg-background">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-2.5 font-semibold tracking-tight">
            <Logo className="size-6" />
            {appName}
          </div>
          <Button variant="tertiary" onPress={onLogIn}>
            Log in
          </Button>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 sm:px-6">
        <section className="flex flex-col items-center pt-10 text-center sm:pt-14">
          <h1 className="text-5xl leading-none font-medium tracking-tighter sm:text-7xl lg:text-[5rem]">
            {title}
          </h1>
          <p className="mt-4 mb-7 text-lg text-balance text-muted">{description}</p>
          {actions}
        </section>
        <section aria-label="How it works" className="pt-10 sm:pt-12">
          {demo}
        </section>
        <section className="pt-28 sm:pt-40">
          <h2 className="mb-10 text-4xl leading-none font-medium tracking-tighter text-balance sm:mb-12 sm:text-[3.375rem]">
            {featuresTitle}
          </h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">{features}</div>
        </section>
        <section className="flex flex-col items-center gap-10 py-32 text-center sm:py-48">
          <h2 className="text-5xl leading-none font-medium tracking-tighter sm:text-7xl lg:text-[5rem]">
            {closing}
          </h2>
          {actions}
        </section>
      </main>
      {footer === undefined ? null : (
        <footer className="flex justify-center gap-6 px-4 pb-10 text-sm text-muted">{footer}</footer>
      )}
    </>
  );
}

type HomeFeatureProps = {
  title: string;
  description: string;
  isWide?: boolean;

  // An example. Its home-appear animations start when it is seen.
  children: ReactNode;
};

export function HomeFeature({ title, description, isWide = false, children }: HomeFeatureProps) {
  const featureRef = useRef<HTMLDivElement>(null);
  const [isSeen, setIsSeen] = useState(false);

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setIsSeen(true);
          observer.disconnect();
        }
      },
      { threshold: 0.5 },
    );
    observer.observe(featureRef.current!);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={featureRef}
      className={`flex flex-col justify-between gap-10 rounded-3xl bg-default/80 p-6 text-lg tracking-tight sm:p-10 dark:bg-surface ${isWide ? "md:col-span-2 md:flex-row-reverse md:items-end" : ""}`}
      style={{ "--home-play": isSeen ? "running" : "paused" } as CSSProperties}
    >
      <div className="flex min-w-0 flex-col gap-3">{children}</div>
      <div>
        <h3 className="font-medium">{title}</h3>
        <p className="text-balance text-muted">{description}</p>
      </div>
    </div>
  );
}

type HomeListProps = {
  rows: { label: string; text: string }[];
};

/**
 * Rows in a HomeFeature, whose texts are typed out one after another.
 */
export function HomeList({ rows }: HomeListProps) {
  return (
    <dl className="rounded-2xl bg-surface px-5 py-2 shadow-lg shadow-black/5 sm:px-7 sm:py-3 dark:bg-default">
      {rows.map(({ label, text }, index) => (
        <div
          key={label}
          className="grid gap-x-6 gap-y-0.5 py-3 sm:grid-cols-2 sm:items-baseline"
        >
          <dt className="text-muted">{label}</dt>
          <dd>
            <TypedText delay={400 + index * 900}>{text}</TypedText>
          </dd>
        </div>
      ))}
    </dl>
  );
}

type TypedTextProps = {
  // In milliseconds.
  delay?: number;
  children: string;
};

/**
 * Text in a HomeFeature that is typed out letter by letter.
 */
export function TypedText({ delay = 0, children }: TypedTextProps) {
  return (
    <>
      <span className="sr-only select-none">{children}</span>
      <span aria-hidden>
        {[...children].map((letter, index) => (
          <span
            key={index}
            className="home-appear"
            style={{ animationDelay: `${delay + index * 35}ms` }}
          >
            {letter}
          </span>
        ))}
      </span>
    </>
  );
}
