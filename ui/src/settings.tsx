import { Card, ToggleButton, ToggleButtonGroup, Typography } from "@heroui/react";
import type { ReactNode } from "react";

import { useAppTheme } from "./app_theme";


type SettingsSectionProps = {
  title: string;
  description?: string;
  children: ReactNode;
};

export function SettingsSection({ title, description, children }: SettingsSectionProps) {
  return (
    <section className="flex flex-col gap-3">
      <div>
        <Typography type="h2" className="text-base">
          {title}
        </Typography>
        {description === undefined ? null : (
          <Typography type="body-sm" color="muted">
            {description}
          </Typography>
        )}
      </div>
      <Card>
        <Card.Content className="gap-5">{children}</Card.Content>
      </Card>
    </section>
  );
}

type SettingsRowProps = {
  title: ReactNode;
  description?: string;

  // The button that changes the setting.
  children?: ReactNode;
};

export function SettingsRow({ title, description, children }: SettingsRowProps) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div className="min-w-0 text-sm">
        <div className="flex items-center gap-2 font-medium">{title}</div>
        {description === undefined ? null : (
          <p className="wrap-anywhere text-pretty text-muted">{description}</p>
        )}
      </div>
      {children}
    </div>
  );
}

export function AppearanceSettings() {
  const { theme, setTheme } = useAppTheme();

  return (
    <SettingsSection title="Appearance">
      <SettingsRow title="Theme">
        <ToggleButtonGroup
          aria-label="Theme"
          disallowEmptySelection
          selectedKeys={[theme]}
          selectionMode="single"
          size="sm"
          onSelectionChange={([newTheme]) => setTheme(String(newTheme))}
        >
          <ToggleButton id="system">System</ToggleButton>
          <ToggleButton id="light">
            <ToggleButtonGroup.Separator />
            Light
          </ToggleButton>
          <ToggleButton id="dark">
            <ToggleButtonGroup.Separator />
            Dark
          </ToggleButton>
        </ToggleButtonGroup>
      </SettingsRow>
    </SettingsSection>
  );
}
