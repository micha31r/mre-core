import {
  ArrowRightFromSquare,
  ChevronRight,
  Gear,
  LayoutSideContentLeft,
} from "@gravity-ui/icons";
import { Avatar, Button, Dropdown, Label, Tooltip, Typography, toast } from "@heroui/react";
import { createContext, useContext, useLayoutEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";

import { useAppTheme } from "./app_theme";
import { getErrorMessage } from "./form_helpers";
import { Logo } from "./logo";
import { openPageHash, usePageHash } from "./page_hash";
import { useStoredValue } from "./stored_value";


const SETTINGS_ID = "settings";
const LOG_OUT_ID = "log_out";

// The bar above the open section, and null in a section that is closed.
const TopBarContext = createContext<HTMLElement | null>(null);

export type AppSection = {
  id: string;
  label: string;
  icon: ReactNode;
  content: ReactNode;

  // Shown next to the section's button, instead of only its name when collapsed.
  tooltip?: ReactNode;

  // Puts the button at the bottom of the sidebar, or on a phone at the end of the top bar.
  isStatus?: boolean;

  // Moves the button to the user's menu on a phone.
  isExtra?: boolean;

  // Keeps what the section holds while another one is open.
  staysMounted?: boolean;
};

type AppFrameProps = {
  appName: string;

  // Whoever is logged in, shown on the button of the menu with the settings.
  userName: string;
  onLogOut: () => Promise<void>;
  sections: AppSection[];

  // The settings page, with its own PageHeader.
  settings: ReactNode;

  // A notice above the whole page.
  banner?: ReactNode;
};

/**
 * The page around a logged-in app: a sidebar with its sections and the user,
 * which turns into a bar of icons at the bottom of a phone.
 */
export function AppFrame({
  appName,
  userName,
  onLogOut,
  sections,
  settings,
  banner,
}: AppFrameProps) {
  useAppTheme();
  const [collapsed, setCollapsed] = useStoredValue("sidebar_collapsed");
  const [topBar, setTopBar] = useState<HTMLElement | null>(null);
  const column = useRef<HTMLDivElement>(null);
  const pageHash = usePageHash();
  const lastPageHash = useRef(pageHash);
  const [openId] = pageHash.split("/");
  const isCollapsed = collapsed !== null;

  // The sections share what scrolls, the column on a wide screen and the page on a
  // phone, so each would open where the last one was.
  useLayoutEffect(() => {
    column.current?.scrollTo(0, 0);
    window.scrollTo(0, 0);

    // A button that opened a page inside a section went away with the page it was on.
    if (pageHash !== lastPageHash.current && document.activeElement === document.body) {
      column.current?.focus({ preventScroll: true });
    }

    lastPageHash.current = pageHash;
  }, [pageHash]);

  const settingsSection: AppSection = {
    id: SETTINGS_ID,
    label: "Settings",
    icon: <Gear />,
    content: settings,
  };
  const allSections = [...sections, settingsSection];
  const openSection = allSections.find((section) => section.id === openId) ?? sections[0];
  const statusSections = sections.filter((section) => section.isStatus);
  const extraSections = sections.filter((section) => section.isExtra);
  const mainSections = sections.filter((section) => !section.isStatus && !section.isExtra);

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
          <nav
            aria-label="Sections"
            className="flex grow flex-col gap-1 max-md:contents max-md:*:w-16"
          >
            {mainSections.map(renderSectionButton)}
            <div className="flex grow flex-col gap-1 max-md:hidden">
              {extraSections.map(renderSectionButton)}
              <div className="grow" />
              {statusSections.map(renderSectionButton)}
            </div>
          </nav>
          <UserMenu
            userName={userName}
            onLogOut={onLogOut}
            extraSections={extraSections}
            isCollapsed={isCollapsed}
          />
        </aside>
        <div
          ref={column}
          className="flex min-w-0 grow flex-col outline-none max-md:pb-14 md:overflow-y-auto"
          tabIndex={-1}
        >
          <header className="sticky top-0 z-10 box-content flex h-14 shrink-0 items-center gap-2 border-b border-separator bg-background px-4">
            <div
              ref={setTopBar}
              className="flex min-w-0 grow items-center justify-between gap-3"
            />
            {statusSections.map((section) => (
              <div key={section.id} className="-me-2 md:hidden">
                <SectionButton isCollapsed section={section} isOpen={section === openSection} />
              </div>
            ))}
          </header>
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

type UserMenuProps = {
  userName: string;
  onLogOut: () => Promise<void>;
  extraSections: AppSection[];
  isCollapsed: boolean;
};

function UserMenu({ userName, onLogOut, extraSections, isCollapsed }: UserMenuProps) {
  async function chooseItem(key: string | number) {
    if (key !== LOG_OUT_ID) {
      openPageHash(String(key));
      return;
    }

    try {
      await onLogOut();
    } catch (error) {
      toast.danger(getErrorMessage(error));
    }
  }

  return (
    <Dropdown>
      <Button
        aria-label="Account"
        className={`max-md:w-16 ${isCollapsed ? "" : "px-1.5 md:w-full md:justify-start"}`}
        isIconOnly={isCollapsed}
        variant="ghost"
      >
        <Avatar className="size-7 shrink-0">
          <Avatar.Fallback className="text-xs">
            {userName.slice(0, 1).toUpperCase()}
          </Avatar.Fallback>
        </Avatar>
        <span className={`truncate ${isCollapsed ? "hidden" : "max-md:hidden"}`}>{userName}</span>
      </Button>
      <Dropdown.Popover placement="top start">
        <Dropdown.Menu aria-label="Account" onAction={chooseItem}>
          {extraSections.map((section) => (
            <Dropdown.Item
              key={section.id}
              id={section.id}
              className="md:hidden"
              textValue={section.label}
            >
              {section.icon}
              <Label>{section.label}</Label>
            </Dropdown.Item>
          ))}
          <Dropdown.Item id={SETTINGS_ID} textValue="Settings">
            <Gear />
            <Label>Settings</Label>
          </Dropdown.Item>
          <Dropdown.Item id={LOG_OUT_ID} textValue="Log out">
            <ArrowRightFromSquare />
            <Label>Log out</Label>
          </Dropdown.Item>
        </Dropdown.Menu>
      </Dropdown.Popover>
    </Dropdown>
  );
}

type ParentLinkProps = {
  // What openPageHash opens.
  hash: string;
  children: string;
};

/**
 * The way back to the page above this one, for the `parent` of a PageHeader.
 */
export function ParentLink({ hash, children }: ParentLinkProps) {
  return (
    <div className="-ms-3 flex shrink-0 items-center text-muted">
      <Button
        className="px-3 text-muted"
        size="sm"
        variant="ghost"
        onPress={() => openPageHash(hash)}
      >
        {children}
      </Button>
      <ChevronRight aria-hidden className="-ms-1 size-3.5" />
    </div>
  );
}

type PageHeaderProps = {
  title: string;

  // A ParentLink.
  parent?: ReactNode;

  // The page's main buttons.
  children?: ReactNode;
};

/**
 * Puts the page's title and buttons into the top bar.
 */
export function PageHeader({ title, parent, children }: PageHeaderProps) {
  const topBar = useContext(TopBarContext);

  if (topBar === null) {
    return null;
  }

  return createPortal(
    <>
      <div className="flex min-w-0 items-center gap-2">
        {parent}
        <Typography type="h1" className="truncate text-base font-medium">
          {title}
        </Typography>
      </div>
      <div className="flex shrink-0 items-center gap-2">{children}</div>
    </>,
    topBar,
  );
}
