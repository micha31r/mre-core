import { ArrowRightFromSquare, Gear, LayoutSideContentLeft } from "@gravity-ui/icons";
import { Avatar, Button, Dropdown, Label, Tooltip, Typography, toast } from "@heroui/react";
import { createContext, useContext, useLayoutEffect, useState } from "react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";

import { AccountSettings } from "./account_settings";
import { useAuth } from "./auth_context";
import { getErrorMessage } from "./form_helpers";
import { Logo } from "./logo";
import { openPageHash, usePageHash } from "./page_hash";
import { useStoredValue } from "./stored_value";


const SETTINGS_ID = "settings";

// The bar above the open section, and null in a section that is closed.
const TopBarContext = createContext<HTMLElement | null>(null);

export type AppSection = {
  id: string;
  label: string;
  icon: ReactNode;
  content: ReactNode;

  // Shown next to the section's button, instead of only its name when collapsed.
  tooltip?: ReactNode;

  // Puts the button at the bottom of the sidebar, above the account.
  isAtBottom?: boolean;

  // Keeps what the section holds while another one is open.
  staysMounted?: boolean;
};

type AppShellProps = {
  sections: AppSection[];

  // The app's own part of the settings page.
  settings?: ReactNode;

  // A notice above the whole page.
  banner?: ReactNode;
};

/**
 * The page around a logged-in app: a sidebar with its sections and the account,
 * which turns into a bar of icons at the bottom of a phone.
 */
export function AppShell({ sections, settings, banner }: AppShellProps) {
  const { appName } = useAuth();
  const [collapsed, setCollapsed] = useStoredValue("sidebar_collapsed");
  const [topBar, setTopBar] = useState<HTMLElement | null>(null);
  const pageHash = usePageHash();
  const [openId] = pageHash.split("/");
  const isCollapsed = collapsed !== null;

  // The sections share what scrolls, the column on a wide screen and the page on a
  // phone, so each would open where the last one was.
  useLayoutEffect(() => {
    topBar?.parentElement?.scrollTo(0, 0);
    window.scrollTo(0, 0);
  }, [topBar, pageHash]);

  const settingsSection: AppSection = {
    id: SETTINGS_ID,
    label: "Settings",
    icon: <Gear />,
    content: <AccountSettings>{settings}</AccountSettings>,
  };
  const allSections = [...sections, settingsSection];
  const openSection = allSections.find((section) => section.id === openId) ?? sections[0];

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
    <div className="flex min-h-dvh flex-col md:h-dvh">
      {banner}
      <div className="flex min-h-0 grow">
        <aside
          className={`z-10 flex shrink-0 border-separator bg-background p-2 max-md:fixed max-md:inset-x-0 max-md:bottom-0 max-md:justify-around max-md:border-t md:flex-col md:gap-4 md:border-e ${isCollapsed ? "" : "md:w-56"}`}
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
        <div className="flex min-w-0 grow flex-col max-md:pb-14 md:overflow-y-auto">
          <header
            ref={setTopBar}
            className="sticky top-0 z-10 box-content flex h-14 shrink-0 items-center justify-between gap-3 border-b border-separator bg-background px-4"
          />
          <main className="flex grow flex-col px-4 pt-6 pb-8 md:px-8">
            {allSections.map((section) => {
              const isOpen = section === openSection;

              if (!isOpen && section.staysMounted !== true) {
                return null;
              }

              return (
                <div
                  key={section.id}
                  className="mx-auto flex w-full max-w-2xl grow flex-col"
                  hidden={!isOpen}
                >
                  <TopBarContext value={isOpen ? topBar : null}>{section.content}</TopBarContext>
                </div>
              );
            })}
          </main>
        </div>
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
        className={isCollapsed ? "" : "gap-3 px-3 md:w-full md:justify-start"}
        isIconOnly={isCollapsed}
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
        className={isCollapsed ? "" : "px-1.5 md:w-full md:justify-start"}
        isIconOnly={isCollapsed}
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

  // The way back to the page above this one.
  parent?: ReactNode;

  // The page's main buttons.
  children?: ReactNode;
};

/**
 * Puts the page's title and buttons into the top bar. The description stays in the page.
 */
export function PageHeader({ title, description, parent, children }: PageHeaderProps) {
  const topBar = useContext(TopBarContext);

  if (topBar === null) {
    return null;
  }

  const bar = (
    <>
      <div className="flex min-w-0 items-center gap-2">
        {parent}
        <Typography type="h1" className="truncate text-base font-medium">
          {title}
        </Typography>
      </div>
      <div className="flex shrink-0 items-center gap-2">{children}</div>
    </>
  );

  return (
    <>
      {createPortal(bar, topBar)}
      {description === undefined ? null : (
        <Typography type="body-sm" color="muted" className="text-pretty">
          {description}
        </Typography>
      )}
    </>
  );
}
