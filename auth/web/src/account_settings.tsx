import { Button, Card, Modal } from "@heroui/react";
import { startRegistration } from "@simplewebauthn/browser";
import type { PublicKeyCredentialCreationOptionsJSON } from "@simplewebauthn/browser";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import type { ReactNode } from "react";

import { apiRequest } from "./api";
import type { Account, Passkey } from "./api";
import { useAuth } from "./auth_context";
import {
  CurrentPasswordField,
  EmailCodeField,
  ErrorAlert,
  FormTextField,
  NewPasswordField,
  SubmitForm,
  SuccessAlert,
  readField,
  useAction,
} from "./form_helpers";


type ShowRecoveryCodes = (recoveryCodes: string[]) => void;

type SectionProps = {
  account: Account;
  showRecoveryCodes: ShowRecoveryCodes;
};

type RecoveryCodesResult = {
  recovery_codes: string[];
};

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
  const loggingOut = useAction();

  return (
    <SettingsCard title="Account" description={`You are logged in as ${account.email}.`}>
      <ErrorAlert error={loggingOut.error} />
      <div>
        <Button
          variant="secondary"
          isPending={loggingOut.isPending}
          onPress={() => loggingOut.run(logOut)}
        >
          Log out
        </Button>
      </div>
    </SettingsCard>
  );
}

function PasswordSection() {
  const [notice, setNotice] = useState<string | null>(null);

  async function changePassword(fields: FormData) {
    setNotice(null);
    await apiRequest("POST", "/v1/password/change", {
      password: readField(fields, "password"),
      new_password: readField(fields, "new_password"),
    });
    setNotice("Your password is changed.");
  }

  return (
    <SettingsCard title="Password" description="Change the password you log in with.">
      <SubmitForm submitLabel="Change password" onSubmit={changePassword}>
        <CurrentPasswordField />
        <NewPasswordField />
        <SuccessAlert message={notice} />
      </SubmitForm>
    </SettingsCard>
  );
}

function EmailSection() {
  const { refreshAccount } = useAuth();
  const [newEmail, setNewEmail] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function requestEmailChange(fields: FormData) {
    const requestedEmail = readField(fields, "new_email");
    setNotice(null);
    await apiRequest("POST", "/v1/email/change", {
      password: readField(fields, "password"),
      new_email: requestedEmail,
    });
    setNewEmail(requestedEmail);
  }

  async function confirmNewEmail(fields: FormData) {
    await apiRequest("POST", "/v1/email/confirm", {
      email: newEmail,
      code: readField(fields, "code"),
    });
    await refreshAccount();
    setNewEmail(null);
    setNotice("Your email is changed.");
  }

  if (newEmail !== null) {
    return (
      <SettingsCard title="Email" description={`We sent a six-digit code to ${newEmail}.`}>
        <SubmitForm
          key="confirm"
          submitLabel="Confirm email"
          onSubmit={confirmNewEmail}
          onCancel={() => setNewEmail(null)}
        >
          <EmailCodeField />
        </SubmitForm>
      </SettingsCard>
    );
  }

  return (
    <SettingsCard title="Email" description="Change the email you log in with.">
      <SubmitForm key="request" submitLabel="Send code" onSubmit={requestEmailChange}>
        <CurrentPasswordField />
        <FormTextField name="new_email" label="New email" type="email" autoComplete="email" />
        <SuccessAlert message={notice} />
      </SubmitForm>
    </SettingsCard>
  );
}

function AuthenticatorAppSection({ account, showRecoveryCodes }: SectionProps) {
  const { refreshAccount } = useAuth();
  const [setupUri, setSetupUri] = useState<string | null>(null);

  async function turnOff(fields: FormData) {
    const password = readField(fields, "password");
    await apiRequest("POST", "/v1/totp/disable", { password });
    await refreshAccount();
  }

  async function setUp(fields: FormData) {
    const password = readField(fields, "password");
    const result = await apiRequest<{ uri: string }>("POST", "/v1/totp/setup", { password });
    setSetupUri(result.uri);
  }

  async function turnOn(fields: FormData) {
    const code = readField(fields, "code");
    const result = await apiRequest<RecoveryCodesResult>("POST", "/v1/totp/enable", { code });
    showRecoveryCodes(result.recovery_codes);
    await refreshAccount();
    setSetupUri(null);
  }

  if (account.totp) {
    return (
      <SettingsCard
        title="Authenticator app"
        description="On. You log in with a code from your authenticator app."
      >
        <SubmitForm submitLabel="Turn off" submitVariant="danger" onSubmit={turnOff}>
          <CurrentPasswordField />
        </SubmitForm>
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
        <SubmitForm submitLabel="Turn on" onSubmit={turnOn} onCancel={() => setSetupUri(null)}>
          <FormTextField
            name="code"
            label="Code from your authenticator app"
            autoComplete="one-time-code"
            inputMode="numeric"
          />
        </SubmitForm>
      </SettingsCard>
    );
  }

  return (
    <SettingsCard
      title="Authenticator app"
      description="Off. Turn it on to also ask for a code from an app when you log in."
    >
      <SubmitForm submitLabel="Set up" onSubmit={setUp}>
        <CurrentPasswordField />
      </SubmitForm>
    </SettingsCard>
  );
}

function PasskeysSection({ account, showRecoveryCodes }: SectionProps) {
  const { refreshAccount } = useAuth();
  const [passkeyToRemove, setPasskeyToRemove] = useState<Passkey | null>(null);

  async function addPasskey(fields: FormData) {
    const optionsJSON = await apiRequest<PublicKeyCredentialCreationOptionsJSON>(
      "POST",
      "/v1/passkeys/register/start",
      { password: readField(fields, "password") },
    );
    const credential = await startRegistration({ optionsJSON });
    const result = await apiRequest<RecoveryCodesResult>(
      "POST",
      "/v1/passkeys/register/finish",
      {
        name: readField(fields, "name"),
        credential,
      },
    );
    showRecoveryCodes(result.recovery_codes);
    await refreshAccount();
  }

  async function removePasskey(passkey: Passkey, fields: FormData) {
    const password = readField(fields, "password");
    await apiRequest("DELETE", `/v1/passkeys/${passkey.id}`, { password });
    await refreshAccount();
    setPasskeyToRemove(null);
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
        <SubmitForm
          key={passkeyToRemove.id}
          submitLabel="Remove passkey"
          submitVariant="danger"
          onSubmit={(fields) => removePasskey(passkeyToRemove, fields)}
          onCancel={() => setPasskeyToRemove(null)}
        >
          <p>Remove the passkey {passkeyToRemove.name}?</p>
          <CurrentPasswordField />
        </SubmitForm>
      )}
      <SubmitForm submitLabel="Add passkey" onSubmit={addPasskey}>
        <FormTextField
          name="name"
          label="Passkey name"
          description="Such as the device or password manager it is saved in."
        />
        <CurrentPasswordField />
      </SubmitForm>
    </SettingsCard>
  );
}

function RecoveryCodesSection({ account, showRecoveryCodes }: SectionProps) {
  const { refreshAccount } = useAuth();
  const hasSecondStep = account.totp || account.passkeys.length > 0;

  async function makeNewCodes(fields: FormData) {
    const password = readField(fields, "password");
    const result = await apiRequest<RecoveryCodesResult>("POST", "/v1/recovery_codes", {
      password,
    });
    showRecoveryCodes(result.recovery_codes);
    await refreshAccount();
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
      <SubmitForm
        submitLabel="Make new codes"
        submitVariant="secondary"
        onSubmit={makeNewCodes}
      >
        <CurrentPasswordField />
      </SubmitForm>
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
