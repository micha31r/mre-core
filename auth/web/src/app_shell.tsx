import { Person } from "@gravity-ui/icons";
import { Button, Typography } from "@heroui/react";
import { useState } from "react";
import type { ReactNode } from "react";

import { AccountSettings } from "./account_settings";
import { useAuth } from "./auth_context";
import { Logo } from "./logo";


export type AppSection = {
  id: string;
  label: string;
  icon: ReactNode;
  content: ReactNode;

  // Keeps what the section holds while another one is open.
  staysMounted?: boolean;
};

/**
 * The page around a logged-in app: a sidebar with its name and sections, and the
 * account settings as the last section.
 */
export function AppShell({ sections }: { sections: AppSection[] }) {
  const { appName } = useAuth();
  const [openSectionId, setOpenSectionId] = useState(sections[0].id);
  const accountSection: AppSection = {
    id: "account",
    label: "Account",
    icon: <Person />,
    content: <AccountSettings />,
  };
  const allSections = [...sections, accountSection];

  return (
    <div className="flex min-h-dvh flex-col md:flex-row">
      <aside className="flex shrink-0 flex-col gap-4 border-separator p-3 max-md:border-b md:sticky md:top-0 md:h-dvh md:w-60 md:border-e">
        <div className="flex items-center gap-3 px-3 pt-2">
          <Logo className="size-6" />
          <span className="font-semibold">{appName}</span>
        </div>
        <nav aria-label="Sections" className="flex gap-1 overflow-x-auto md:flex-col">
          {allSections.map((section) => {
            const isOpen = section.id === openSectionId;

            return (
              <Button
                key={section.id}
                aria-current={isOpen ? "page" : undefined}
                className="shrink-0 justify-start md:w-full"
                variant={isOpen ? "tertiary" : "ghost"}
                onPress={() => setOpenSectionId(section.id)}
              >
                {section.icon}
                {section.label}
              </Button>
            );
          })}
        </nav>
      </aside>
      <main className="min-w-0 grow px-4 py-6 md:px-8 md:py-8">
        {allSections.map((section) => {
          const isOpen = section.id === openSectionId;

          if (!isOpen && section.staysMounted !== true) {
            return null;
          }

          return (
            <div key={section.id} className="mx-auto max-w-5xl" hidden={!isOpen}>
              {section.content}
            </div>
          );
        })}
      </main>
    </div>
  );
}

type PageHeaderProps = {
  title: string;
  description?: string;

  // The page's main button.
  children?: ReactNode;
};

export function PageHeader({ title, description, children }: PageHeaderProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div className="flex flex-col gap-1">
        <Typography type="h1" className="text-xl">
          {title}
        </Typography>
        {description === undefined ? null : (
          <Typography type="body-sm" color="muted">
            {description}
          </Typography>
        )}
      </div>
      {children}
    </div>
  );
}
