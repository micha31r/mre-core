import { Spinner } from "@heroui/react";


export function LoadingPage() {
  return (
    <div className="flex min-h-dvh items-center justify-center">
      <Spinner color="current" aria-label="Loading" />
    </div>
  );
}
