import { Pause, Play } from "@gravity-ui/icons";
import { Button, Tabs } from "@heroui/react";
import type { ReactNode } from "react";


type Scene = {
  id: string;
  label: string;
  content: ReactNode;
};

type HomeDemoFrameProps = {
  scenes: Scene[];
  openId: string;
  onOpen: (id: string) => void;
  isPlaying: boolean;
  onTogglePlaying: () => void;

  // Goes below the open scene.
  children?: ReactNode;
};

/**
 * Scenes in front of the app's own `/home_backdrop.webp`, with a tab for each.
 */
export function HomeDemoFrame({
  scenes,
  openId,
  onOpen,
  isPlaying,
  onTogglePlaying,
  children,
}: HomeDemoFrameProps) {
  return (
    <Tabs
      className="items-center gap-4"
      selectedKey={openId}
      onSelectionChange={(id) => onOpen(String(id))}
    >
      <div className="order-last flex items-center gap-2">
        <Tabs.ListContainer>
          <Tabs.List aria-label="Examples">
            {scenes.map(({ id, label }) => (
              <Tabs.Tab key={id} id={id}>
                {label}
                <Tabs.Indicator />
              </Tabs.Tab>
            ))}
          </Tabs.List>
        </Tabs.ListContainer>
        <Button
          isIconOnly
          aria-label={isPlaying ? "Pause" : "Play"}
          variant="tertiary"
          onPress={onTogglePlaying}
        >
          {isPlaying ? <Pause /> : <Play />}
        </Button>
      </div>
      <div className="relative isolate flex w-full flex-col items-center overflow-hidden rounded-2xl px-4 pt-6 pb-5 sm:rounded-3xl sm:px-12 sm:pt-10">
        <img
          alt=""
          className="absolute inset-0 -z-10 size-full object-cover dark:brightness-75"
          src="/home_backdrop.webp"
        />
        {scenes.map(({ id, content }) => (
          <Tabs.Panel key={id} className="w-full max-w-3xl p-0" id={id}>
            {content}
          </Tabs.Panel>
        ))}
        {children}
      </div>
    </Tabs>
  );
}

type HomeWindowProps = {
  title: string;

  // Sets the height, which keeps the page still when another scene opens.
  className: string;
  children: ReactNode;
};

export function HomeWindow({ title, className, children }: HomeWindowProps) {
  return (
    <div
      className={`flex flex-col overflow-hidden rounded-xl bg-surface text-sm shadow-2xl ring-1 ring-black/10 ${className}`}
    >
      <div className="relative flex h-10 shrink-0 items-center justify-center border-b border-separator text-sm font-medium">
        <div className="absolute left-4 flex gap-2">
          {["close", "minimize", "zoom"].map((button) => (
            <span key={button} className="size-3 rounded-full bg-default" />
          ))}
        </div>
        {title}
      </div>
      {children}
    </div>
  );
}
