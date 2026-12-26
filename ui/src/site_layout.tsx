import { Button } from "@heroui/react";
import type { ReactNode } from "react";

import { Logo } from "./logo";


export type SiteLayoutProps = {
  appName: string;
  onLogIn: () => void;

  // The main buttons, below the closing words and at the top of the home page.
  actions: ReactNode;
  closing: string;

  // Links, such as to the privacy policy.
  footer?: ReactNode;
  children: ReactNode;
};

/**
 * What every page for visitors has around it. HomeLayout includes it.
 */
export function SiteLayout({
  appName,
  onLogIn,
  actions,
  closing,
  footer,
  children,
}: SiteLayoutProps) {
  return (
    <>
      <header className="sticky top-0 z-10 bg-background">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <a href="/" className="flex items-center gap-2.5 font-semibold tracking-tight">
            <Logo className="size-6" />
            {appName}
          </a>
          <Button variant="tertiary" onPress={onLogIn}>
            Log in
          </Button>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 sm:px-6">
        {children}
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
