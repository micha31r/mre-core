import { Button, Card, Form, Modal } from "@heroui/react";
import { startRegistration } from "@simplewebauthn/browser";
import type { PublicKeyCredentialCreationOptionsJSON } from "@simplewebauthn/browser";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import type { ReactNode, SyntheticEvent } from "react";

import { apiRequest } from "./api";
import type { Account, Passkey } from "./api";
import { useAuth } from "./auth_context";
import {
  CurrentPasswordField,
  EmailCodeField,
  ErrorAlert,
  FormTextField,
  NewPasswordField,
  SuccessAlert,
  readField,
  useFormSubmission,
} from "./form_helpers";


type ShowRecoveryCodes = (recoveryCodes: string[]) => void;

type SectionProps = {
  account: Account;
  showRecoveryCodes: ShowRecoveryCodes;
};

type RecoveryCodesResult = {
  recovery_codes: string[];
};

type RegisteredPasskey = Passkey & RecoveryCodesResult;

export function AccountSettings() {
  const { account } = useAuth();
  const [recoveryCodes, setRecoveryCodes] = useState<string[]>([]);

  if (account === null) {
    return null;
  }

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-4">
      <AccountSection account={account} />
      <PasswordSection />
      <EmailSection />
      <AuthenticatorAppSection account={account} showRecoveryCodes={setRecoveryCodes} />
      <PasskeysSection account={account} showRecoveryCodes={setRecoveryCodes} />
      <RecoveryCodesSection account={account} showRecoveryCodes={setRecoveryCodes} />
      <RecoveryCodesModal recoveryCodes={recoveryCodes} onClose={() => setRecoveryCodes([])} />
    </div>
  );
}

type SettingsCardProps = {
  title: string;
  description: string;
  children?: ReactNode;
};

function SettingsCard({ title, description, children }: SettingsCardProps) {
  return (
    <Card>
      <Card.Header>
        <Card.Title>{title}</Card.Title>
        <Card.Description>{description}</Card.Description>
      </Card.Header>
      <Card.Content className="flex flex-col gap-4">{children}</Card.Content>
    </Card>
  );
}

function AccountSection({ account }: { account: Account }) {
  const { logOut } = useAuth();
  const submission = useFormSubmission();

  return (
    <SettingsCard title="Account" description={`You are logged in as ${account.email}.`}>
      <ErrorAlert error={submission.error} />
      <div>
        <Button
          variant="secondary"
          isPending={submission.isPending}
          onPress={() => submission.run(logOut)}
        >
          Log out
        </Button>
      </div>
    </SettingsCard>
  );
}

function PasswordSection() {
  const submission = useFormSubmission();
  const [notice, setNotice] = useState<string | null>(null);

  function handleSubmit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const password = readField(fields, "password");
    const newPassword = readField(fields, "new_password");
    setNotice(null);

    submission.run(async () => {
      await apiRequest("POST", "/v1/password/change", {
        password,
        new_password: newPassword,
      });
      form.reset();
      setNotice("Your password is changed.");
    });
  }

  return (
    <SettingsCard title="Password" description="Change the password you log in with.">
      <Form className="flex flex-col gap-4" onSubmit={handleSubmit}>
        <CurrentPasswordField />
        <NewPasswordField />
        <ErrorAlert error={submission.error} />
        <SuccessAlert message={notice} />
        <div>
          <Button type="submit" isPending={submission.isPending}>
            Change password
          </Button>
        </div>
      </Form>
    </SettingsCard>
  );
}

function EmailSection() {
  const { refreshAccount } = useAuth();
  const submission = useFormSubmission();
  const [newEmail, setNewEmail] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function requestEmailChange(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const password = readField(fields, "password");
    const requestedEmail = readField(fields, "new_email");
    setNotice(null);

    submission.run(async () => {
      await apiRequest("POST", "/v1/email/change", {
        password,
        new_email: requestedEmail,
      });
      setNewEmail(requestedEmail);
    });
  }

  function confirmNewEmail(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const code = readField(fields, "code");

    submission.run(async () => {
      await apiRequest("POST", "/v1/email/confirm", {
        email: newEmail,
        code,
      });
      await refreshAccount();
      setNewEmail(null);
      setNotice("Your email is changed.");
    });
  }

  if (newEmail !== null) {
    return (
      <SettingsCard title="Email" description={`We sent a six-digit code to ${newEmail}.`}>
        <Form className="flex flex-col gap-4" onSubmit={confirmNewEmail}>
          <EmailCodeField />
          <ErrorAlert error={submission.error} />
          <div className="flex gap-2">
            <Button type="submit" isPending={submission.isPending}>
              Confirm email
            </Button>
            <Button variant="ghost" onPress={() => setNewEmail(null)}>
              Cancel
            </Button>
          </div>
        </Form>
      </SettingsCard>
    );
  }

  return (
    <SettingsCard title="Email" description="Change the email you log in with.">
      <Form className="flex flex-col gap-4" onSubmit={requestEmailChange}>
        <CurrentPasswordField />
        <FormTextField name="new_email" label="New email" type="email" autoComplete="email" />
        <ErrorAlert error={submission.error} />
        <SuccessAlert message={notice} />
        <div>
          <Button type="submit" isPending={submission.isPending}>
            Send code
          </Button>
        </div>
      </Form>
    </SettingsCard>
  );
}

function AuthenticatorAppSection({ account, showRecoveryCodes }: SectionProps) {
  const { refreshAccount } = useAuth();
  const submission = useFormSubmission();
  const [setupUri, setSetupUri] = useState<string | null>(null);

  function turnOff(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const password = readField(fields, "password");

    submission.run(async () => {
      await apiRequest("POST", "/v1/totp/disable", { password });
      await refreshAccount();
    });
  }

  function setUp(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const password = readField(fields, "password");

    submission.run(async () => {
      const result = await apiRequest<{ uri: string }>("POST", "/v1/totp/setup", { password });
      setSetupUri(result.uri);
    });
  }

  function turnOn(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const code = readField(fields, "code");

    submission.run(async () => {
      const result = await apiRequest<RecoveryCodesResult>("POST", "/v1/totp/enable", { code });
      showRecoveryCodes(result.recovery_codes);
      await refreshAccount();
      setSetupUri(null);
    });
  }

  if (account.totp) {
    return (
      <SettingsCard
        title="Authenticator app"
        description="On. You log in with a code from your authenticator app."
      >
        <Form className="flex flex-col gap-4" onSubmit={turnOff}>
          <CurrentPasswordField />
          <ErrorAlert error={submission.error} />
          <div>
            <Button type="submit" variant="danger" isPending={submission.isPending}>
              Turn off
            </Button>
          </div>
        </Form>
      </SettingsCard>
    );
  }

  if (setupUri !== null) {
    return (
      <SettingsCard
        title="Authenticator app"
        description="Scan this QR code with your authenticator app, or enter the link."
      >
        <QRCodeSVG value={setupUri} />
        <code className="break-all">{setupUri}</code>
        <Form className="flex flex-col gap-4" onSubmit={turnOn}>
          <FormTextField
            name="code"
            label="Code from your authenticator app"
            autoComplete="one-time-code"
            inputMode="numeric"
          />
          <ErrorAlert error={submission.error} />
          <div className="flex gap-2">
            <Button type="submit" isPending={submission.isPending}>
              Turn on
            </Button>
            <Button variant="ghost" onPress={() => setSetupUri(null)}>
              Cancel
            </Button>
          </div>
        </Form>
      </SettingsCard>
    );
  }

  return (
    <SettingsCard
      title="Authenticator app"
      description="Off. Turn it on to also ask for a code from an app when you log in."
    >
      <Form className="flex flex-col gap-4" onSubmit={setUp}>
        <CurrentPasswordField />
        <ErrorAlert error={submission.error} />
        <div>
          <Button type="submit" isPending={submission.isPending}>
            Set up
          </Button>
        </div>
      </Form>
    </SettingsCard>
  );
}

function PasskeysSection({ account, showRecoveryCodes }: SectionProps) {
  const { refreshAccount } = useAuth();
  const addSubmission = useFormSubmission();
  const removeSubmission = useFormSubmission();
  const [passkeyToRemove, setPasskeyToRemove] = useState<Passkey | null>(null);

  function addPasskey(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const name = readField(fields, "name");
    const password = readField(fields, "password");

    addSubmission.run(async () => {
      const optionsJSON = await apiRequest<PublicKeyCredentialCreationOptionsJSON>(
        "POST",
        "/v1/passkeys/register/start",
        { password },
      );
      const credential = await startRegistration({ optionsJSON });
      const registeredPasskey = await apiRequest<RegisteredPasskey>(
        "POST",
        "/v1/passkeys/register/finish",
        {
          name,
          credential,
        },
      );
      showRecoveryCodes(registeredPasskey.recovery_codes);
      form.reset();
      await refreshAccount();
    });
  }

  function removePasskey(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();

    if (passkeyToRemove === null) {
      return;
    }

    const fields = new FormData(event.currentTarget);
    const password = readField(fields, "password");
    const passkeyPath = `/v1/passkeys/${passkeyToRemove.id}`;

    removeSubmission.run(async () => {
      await apiRequest("DELETE", passkeyPath, { password });
      await refreshAccount();
      setPasskeyToRemove(null);
    });
  }

  let description = "You have no passkeys. Add one to also ask for it when you log in.";

  if (account.passkeys.length > 0) {
    description = "You also log in with one of these passkeys.";
  }

  return (
    <SettingsCard title="Passkeys" description={description}>
      {account.passkeys.map((passkey) => (
        <div key={passkey.id} className="flex items-center justify-between gap-2">
          <span>{passkey.name}</span>
          <Button size="sm" variant="danger-soft" onPress={() => setPasskeyToRemove(passkey)}>
            Remove
          </Button>
        </div>
      ))}
      {passkeyToRemove === null ? null : (
        <Form className="flex flex-col gap-4" onSubmit={removePasskey}>
          <p>Remove the passkey {passkeyToRemove.name}?</p>
          <CurrentPasswordField />
          <ErrorAlert error={removeSubmission.error} />
          <div className="flex gap-2">
            <Button type="submit" variant="danger" isPending={removeSubmission.isPending}>
              Remove passkey
            </Button>
            <Button variant="ghost" onPress={() => setPasskeyToRemove(null)}>
              Cancel
            </Button>
          </div>
        </Form>
      )}
      <Form className="flex flex-col gap-4" onSubmit={addPasskey}>
        <FormTextField
          name="name"
          label="Passkey name"
          description="Such as the device or password manager it is saved in."
        />
        <CurrentPasswordField />
        <ErrorAlert error={addSubmission.error} />
        <div>
          <Button type="submit" isPending={addSubmission.isPending}>
            Add passkey
          </Button>
        </div>
      </Form>
    </SettingsCard>
  );
}

function RecoveryCodesSection({ account, showRecoveryCodes }: SectionProps) {
  const { refreshAccount } = useAuth();
  const submission = useFormSubmission();
  const hasSecondStep = account.totp || account.passkeys.length > 0;

  function makeNewCodes(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const password = readField(fields, "password");

    submission.run(async () => {
      const result = await apiRequest<RecoveryCodesResult>("POST", "/v1/recovery_codes", {
        password,
      });
      showRecoveryCodes(result.recovery_codes);
      await refreshAccount();
    });
  }

  if (!hasSecondStep) {
    return (
      <SettingsCard
        title="Recovery codes"
        description="Turn on the authenticator app or add a passkey to get recovery codes."
      />
    );
  }

  return (
    <SettingsCard
      title="Recovery codes"
      description={`You have ${account.recovery_codes_left} recovery codes left.`}
    >
      <Form className="flex flex-col gap-4" onSubmit={makeNewCodes}>
        <CurrentPasswordField />
        <ErrorAlert error={submission.error} />
        <div>
          <Button type="submit" variant="secondary" isPending={submission.isPending}>
            Make new codes
          </Button>
        </div>
      </Form>
    </SettingsCard>
  );
}

type RecoveryCodesModalProps = {
  recoveryCodes: string[];
  onClose: () => void;
};

function RecoveryCodesModal({ recoveryCodes, onClose }: RecoveryCodesModalProps) {
  return (
    <Modal.Backdrop
      isOpen={recoveryCodes.length > 0}
      isDismissable={false}
      isKeyboardDismissDisabled
    >
      <Modal.Container>
        <Modal.Dialog>
          <Modal.Header>
            <Modal.Heading>Save your recovery codes</Modal.Heading>
          </Modal.Header>
          <Modal.Body className="flex flex-col gap-4">
            <p>
              Each code logs you in once when you cannot use your authenticator app or passkey.
              Save them somewhere safe now, because they are shown only this once. New codes
              replace any old ones.
            </p>
            <ul className="font-mono">
              {recoveryCodes.map((recoveryCode) => (
                <li key={recoveryCode}>{recoveryCode}</li>
              ))}
            </ul>
          </Modal.Body>
          <Modal.Footer>
            <Button onPress={onClose}>I saved them</Button>
          </Modal.Footer>
        </Modal.Dialog>
      </Modal.Container>
    </Modal.Backdrop>
  );
}
