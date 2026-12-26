import type { ReactNode } from "react";
import { Link } from "react-aria-components";

import { LinkButton } from "./link_button";
import { Logo } from "./logo";


export type SiteLayoutProps = {
  appName: string;

  // Shows a button to the source code on GitHub.
  repositoryUrl?: string;

  // The address of the login. Leave it out of a copy that has no accounts for visitors.
  logInHref?: string;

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
  repositoryUrl,
  logInHref,
  actions,
  closing,
  footer,
  children,
}: SiteLayoutProps) {
  return (
    <>
      <header className="sticky top-0 z-10 bg-background">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link
            href="/"
            className="flex items-center gap-2.5 rounded-lg font-semibold tracking-tight outline-none focus-visible:status-focused"
          >
            <Logo className="size-6" />
            {appName}
          </Link>
          <div className="flex items-center gap-2">
            {repositoryUrl === undefined ? null : (
              <LinkButton href={repositoryUrl} variant="tertiary">
                <GitHubLogo />
                Clone
              </LinkButton>
            )}
            {logInHref === undefined ? null : (
              <LinkButton href={logInHref} variant="tertiary">
                Log in
              </LinkButton>
            )}
          </div>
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

function GitHubLogo() {
  return (
    <svg className="size-4" viewBox="0 0 16 16" fill="currentColor" aria-hidden>
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8" />
    </svg>
  );
}
