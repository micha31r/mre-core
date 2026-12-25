import { Switch } from "@heroui/react";

import { SettingsRow, SettingsSection } from "./account_settings";
import { useStoredValue } from "./stored_value";


const DEBUG_MODE_KEY = "debug_mode";

export function useDebugMode(): boolean {
  const [debugMode] = useStoredValue(DEBUG_MODE_KEY);
  return debugMode !== null;
}

type DebugSettingsProps = {
  // What debug mode adds to the app.
  description: string;
};

/**
 * The part of an app's settings that turns on its tools for testing.
 */
export function DebugSettings({ description }: DebugSettingsProps) {
  const [debugMode, setDebugMode] = useStoredValue(DEBUG_MODE_KEY);

  return (
    <SettingsSection title="Advanced">
      <SettingsRow title="Debug mode" description={description}>
        <Switch
          aria-label="Debug mode"
          isSelected={debugMode !== null}
          onChange={(isOn) => setDebugMode(isOn ? "on" : null)}
        >
          <Switch.Content>
            <Switch.Control>
              <Switch.Thumb />
            </Switch.Control>
          </Switch.Content>
        </Switch>
      </SettingsRow>
    </SettingsSection>
  );
}
