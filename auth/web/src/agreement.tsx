import { Button, toast } from "@heroui/react";
import { createContext, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";

import { ErrorAlert, FormDialog, ScreenCard, SettingsRow, useAction } from "../../../ui/src";
import { apiRequest } from "./api";
import { useAuth } from "./auth_context";
import { LoadingPage } from "./loading_page";


type Agreement = {
  type: string;
  version: string;
};

// How to withdraw each type of agreement that the page is behind.
const WithdrawContext = createContext<Record<string, () => Promise<void>>>({});

type RequireAgreementProps = {
  // Tells the agreements of an app apart, such as "terms".
  type: string;

  // Change it with the text, and everybody is asked again.
  version: string;
  title: string;
  description: string;

  // What the person agrees to, below the description.
  details: ReactNode;

  agreeLabel?: string;
  refuseLabel?: string;

  // Why the app cannot be used without it.
  refusal: { title: string; description: string };
  children: ReactNode;
};

/**
 * Shows its children to someone who has agreed, and asks everybody else first. It goes
 * inside RequireAuth, because the account keeps what was signed.
 */
export function RequireAgreement({
  type,
  version,
  title,
  description,
  details,
  agreeLabel = "Agree",
  refuseLabel = "Don’t agree",
  refusal,
  children,
}: RequireAgreementProps) {
  const { appName, logOut } = useAuth();
  const otherWithdrawals = useContext(WithdrawContext);
  const loading = useAction();
  const signing = useAction();

  // Null until it is loaded.
  const [isSigned, setIsSigned] = useState<boolean | null>(null);

  useEffect(() => {
    function load() {
      loading.run(async () => {
        const agreements = await apiRequest<Agreement[]>("GET", "/v1/agreements");
        setIsSigned(
          agreements.some((signed) => signed.type === type && signed.version === version),
        );
      });
    }

    load();

    // The person can withdraw it in another tab or app.
    window.addEventListener("focus", load);

    return () => window.removeEventListener("focus", load);
  }, [type, version]);

  function sign() {
    signing.run(async () => {
      await apiRequest("POST", "/v1/agreements", { type, version, app: `${appName} website` });
      setIsSigned(true);
    });
  }

  async function withdraw() {
    await apiRequest("DELETE", `/v1/agreements/${type}`);
    setIsSigned(false);
  }

  if (isSigned) {
    return (
      <WithdrawContext value={{ ...otherWithdrawals, [type]: withdraw }}>
        {children}
      </WithdrawContext>
    );
  }

  if (isSigned === null && loading.error === null) {
    return <LoadingPage />;
  }

  return (
    <ScreenCard title={title} description={description}>
      {details}
      <ErrorAlert error={signing.error ?? loading.error} />
      <div className="grid grid-cols-2 gap-2">
        <FormDialog
          trigger={
            <Button fullWidth isDisabled={signing.isPending} variant="tertiary">
              {refuseLabel}
            </Button>
          }
          title={refusal.title}
          description={refusal.description}
          submitLabel="Log out"
          submitVariant="danger"
          onSubmit={logOut}
        />
        <Button fullWidth isPending={signing.isPending} onPress={sign}>
          {agreeLabel}
        </Button>
      </div>
    </ScreenCard>
  );
}

type AgreementRowProps = {
  // The type of a RequireAgreement around it.
  type: string;
  title: string;

  // What happens without it.
  description: string;
};

/**
 * Withdraws an agreement, for the app's part of the settings.
 */
export function AgreementRow({ type, title, description }: AgreementRowProps) {
  const withdraw = useContext(WithdrawContext)[type];

  return (
    <SettingsRow title={title}>
      <FormDialog
        trigger={
          <Button aria-label={`Stop ${title.toLowerCase()}`} size="sm" variant="danger-soft">
            Stop
          </Button>
        }
        title={`Stop ${title.toLowerCase()}?`}
        description={description}
        submitLabel="Stop"
        submitVariant="danger"
        onSubmit={async () => {
          await withdraw();
          toast(`${title} stopped`);
        }}
      />
    </SettingsRow>
  );
}
