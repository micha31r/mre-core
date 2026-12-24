import { Card } from "@heroui/react";
import type { ReactNode } from "react";


type ScreenCardProps = {
  title: string;
  description?: string;
  children: ReactNode;
};

export function ScreenCard({ title, description, children }: ScreenCardProps) {
  return (
    <div className="flex justify-center p-4">
      <Card className="w-full max-w-md">
        <Card.Header>
          <Card.Title>{title}</Card.Title>
          {description === undefined ? null : <Card.Description>{description}</Card.Description>}
        </Card.Header>
        <Card.Content className="flex flex-col gap-4">{children}</Card.Content>
      </Card>
    </div>
  );
}
