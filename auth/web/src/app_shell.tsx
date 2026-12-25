import { ArrowRightFromSquare, Gear, LayoutSideContentLeft } from "@gravity-ui/icons";
import { Avatar, Button, Dropdown, Label, Tooltip, Typography, toast } from "@heroui/react";
import type { ReactNode } from "react";

import { AccountSettings } from "./account_settings";
import { useAuth } from "./auth_context";
import { getErrorMessage } from "./form_helpers";
import { Logo } from "./logo";
import { openPageHash, usePageHash } from "./page_hash";
import { useStoredValue } from "./stored_value";


const SETTINGS_ID = "settings";

export type AppSection = {
  id: string;
  label: string;
  icon: ReactNode;
  content: ReactNode;

  // Shown next to the section's button, instead of only its name when collapsed.
  tooltip?: ReactNode;

  // Puts the button at the bottom of the sidebar, above the account.
  isAtBottom?: boolean;

  // For tables and charts, which need more room than a single column.
  isWide?: boolean;

  // Keeps what the section holds while another one is open.
  staysMounted?: boolean;
};

type AppShellProps = {
  sections: AppSection[];

  // The app's own part of the settings page.
  settings?: ReactNode;

  // A notice above every section.
  banner?: ReactNode;
};

/**
 * The page around a logged-in app: a sidebar with its sections and the account,
 * which turns into a bar of icons at the bottom of a phone.
 */
export function AppShell({ sections, settings, banner }: AppShellProps) {
  const { appName } = useAuth();
  const [collapsed, setCollapsed] = useStoredValue("sidebar_collapsed");
  const pageHash = usePageHash();
  const isCollapsed = collapsed !== null;

  const settingsSection: AppSection = {
    id: SETTINGS_ID,
    label: "Settings",
    icon: <Gear />,
    content: <AccountSettings>{settings}</AccountSettings>,
  };
  const allSections = [...sections, settingsSection];
  const openSection = allSections.find((section) => section.id === pageHash) ?? sections[0];

  function renderSectionButton(section: AppSection) {
    return (
      <SectionButton
        key={section.id}
        section={section}
        isOpen={section === openSection}
        isCollapsed={isCollapsed}
      />
    );
  }

  return (
    <div className="flex min-h-dvh">
      <aside
        className={`z-10 flex shrink-0 border-separator bg-background p-2 max-md:fixed max-md:inset-x-0 max-md:bottom-0 max-md:justify-around max-md:border-t md:sticky md:top-0 md:h-dvh md:flex-col md:gap-4 md:border-e ${isCollapsed ? "md:w-14" : "md:w-56"}`}
      >
        <div className="flex h-10 items-center justify-between max-md:hidden">
          {isCollapsed ? null : (
            <div className="flex items-center gap-2 ps-2">
              <Logo className="size-5" />
              <span className="font-semibold">{appName}</span>
            </div>
          )}
          <Button
            isIconOnly
            variant="ghost"
            aria-label={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            onPress={() => setCollapsed(isCollapsed ? null : "yes")}
          >
            <LayoutSideContentLeft />
          </Button>
        </div>
        <nav aria-label="Sections" className="flex grow gap-1 max-md:justify-around md:flex-col">
          {sections.filter((section) => !section.isAtBottom).map(renderSectionButton)}
          <div className="grow max-md:hidden" />
          {sections.filter((section) => section.isAtBottom).map(renderSectionButton)}
        </nav>
        <AccountMenu isCollapsed={isCollapsed} />
      </aside>
      <div className="flex min-w-0 grow flex-col max-md:pb-16">
        {banner}
        <main className="px-4 py-8 md:px-8 md:py-12">
          {allSections.map((section) => {
            const isOpen = section === openSection;

            if (!isOpen && section.staysMounted !== true) {
              return null;
            }

            return (
              <div
                key={section.id}
                className={`mx-auto ${section.isWide ? "max-w-4xl" : "max-w-2xl"}`}
                hidden={!isOpen}
              >
                {section.content}
              </div>
            );
          })}
        </main>
      </div>
    </div>
  );
}

type SectionButtonProps = {
  section: AppSection;
  isOpen: boolean;
  isCollapsed: boolean;
};

function SectionButton({ section, isOpen, isCollapsed }: SectionButtonProps) {
  return (
    <Tooltip
      delay={300}
      closeDelay={0}
      isDisabled={section.tooltip === undefined && !isCollapsed}
    >
      <Button
        aria-label={section.label}
        aria-current={isOpen ? "page" : undefined}
        className={`w-full gap-3 px-3 max-md:w-auto ${isCollapsed ? "" : "md:justify-start"}`}
        variant={isOpen ? "tertiary" : "ghost"}
        onPress={() => openPageHash(section.id)}
      >
        {section.icon}
        <span className={isCollapsed ? "hidden" : "max-md:hidden"}>{section.label}</span>
      </Button>
      <Tooltip.Content placement="right">{section.tooltip ?? section.label}</Tooltip.Content>
    </Tooltip>
  );
}

function AccountMenu({ isCollapsed }: { isCollapsed: boolean }) {
  const { account, logOut } = useAuth();
  const email = account?.email ?? "";

  async function chooseItem(key: string | number) {
    if (key === SETTINGS_ID) {
      openPageHash(SETTINGS_ID);
      return;
    }

    try {
      await logOut();
    } catch (error) {
      toast.danger(getErrorMessage(error));
    }
  }

  return (
    <Dropdown>
      <Button
        aria-label="Account"
        className={`w-full gap-2 px-1.5 max-md:w-auto ${isCollapsed ? "" : "md:justify-start"}`}
        variant="ghost"
      >
        <Avatar className="size-7 shrink-0">
          <Avatar.Fallback className="text-xs">{email.slice(0, 1).toUpperCase()}</Avatar.Fallback>
        </Avatar>
        <span className={`truncate ${isCollapsed ? "hidden" : "max-md:hidden"}`}>{email}</span>
      </Button>
      <Dropdown.Popover placement="top start">
        <Dropdown.Menu aria-label="Account" onAction={chooseItem}>
          <Dropdown.Item id={SETTINGS_ID} textValue="Settings">
            <Gear />
            <Label>Settings</Label>
          </Dropdown.Item>
          <Dropdown.Item id="log_out" textValue="Log out">
            <ArrowRightFromSquare />
            <Label>Log out</Label>
          </Dropdown.Item>
        </Dropdown.Menu>
      </Dropdown.Popover>
    </Dropdown>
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
          <Typography type="body-sm" color="muted" className="text-pretty">
            {description}
          </Typography>
        )}
      </div>
      {children}
    </div>
  );
}
