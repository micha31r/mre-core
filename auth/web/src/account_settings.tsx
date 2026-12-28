import {
  Button,
  Card,
  Chip,
  Modal,
  toast,
} from "@heroui/react";
import { startRegistration } from "@simplewebauthn/browser";
import type { PublicKeyCredentialCreationOptionsJSON } from "@simplewebauthn/browser";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import type { ReactNode } from "react";

import {
  AppearanceSettings,
  Dialog,
  DialogForm,
  FormDialog,
  FormTextField,
  PageHeader,
  SettingsRow,
  SettingsSection,
  SixDigitCodeField,
  readField,
} from "../../../ui/src";
import { apiRequest } from "./api";
import type { Account, Passkey } from "./api";
import { useAuth } from "./auth_context";
import { maskEmail } from "./mask_email";
import { CurrentPasswordField, NewPasswordField } from "./password_fields";


type ShowRecoveryCodes = (recoveryCodes: string[]) => void;

type RowProps = {
  account: Account;
  showRecoveryCodes: ShowRecoveryCodes;
};

// The forms that need more than one step, or show recovery codes, close their own dialog.
type FormProps = {
  close: () => void;
};

type RecoveryCodesResult = {
  recovery_codes: string[];
};

type AccountSettingsProps = {
  // The app's own settings.
  children?: ReactNode;
  canDeleteAccount?: boolean;
};

export function AccountSettings({ children, canDeleteAccount = true }: AccountSettingsProps) {
  return (
    <div className="gray-accent flex flex-col gap-8">
      <PageHeader title="Settings" />
      <AccountSections canDeleteAccount={canDeleteAccount} />
      <AppearanceSettings />
      {children}
    </div>
  );
}

/**
 * What an app on a computer or phone opens to change the account.
 */
export function AccountPage() {
  return (
    <main className="gray-accent mx-auto flex max-w-2xl flex-col gap-8 px-4 py-8">
      <AccountSections canDeleteAccount />
    </main>
  );
}

function AccountSections({ canDeleteAccount }: { canDeleteAccount: boolean }) {
  const { account } = useAuth();
  const [recoveryCodes, setRecoveryCodes] = useState<string[]>([]);

  if (account === null) {
    return null;
  }

  return (
    <>
      <SettingsSection title="Account">
        <EmailRow account={account} />
        <PasswordRow />
        {canDeleteAccount ? <DeleteAccountRow /> : null}
      </SettingsSection>
      <SettingsSection title="Second step" description="Asked for after your password.">
        <AuthenticatorAppRow account={account} showRecoveryCodes={setRecoveryCodes} />
        <PasskeyRows account={account} showRecoveryCodes={setRecoveryCodes} />
        <RecoveryCodesRow account={account} showRecoveryCodes={setRecoveryCodes} />
      </SettingsSection>
      <RecoveryCodesModal recoveryCodes={recoveryCodes} onClose={() => setRecoveryCodes([])} />
    </>
  );
}

function EmailRow({ account }: { account: Account }) {
  return (
    <SettingsRow title="Email" description={maskEmail(account.email)}>
      <Dialog
        trigger={
          <Button size="sm" variant="tertiary">
            Change email
          </Button>
        }
      >
        {(close) => <EmailForm close={close} />}
      </Dialog>
    </SettingsRow>
  );
}

function EmailForm({ close }: FormProps) {
  const { refreshAccount } = useAuth();
  const [newEmail, setNewEmail] = useState<string | null>(null);

  async function requestEmailChange(fields: FormData) {
    const requestedEmail = readField(fields, "new_email");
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
    close();
    toast.success("Your email is changed.");
  }

  if (newEmail !== null) {
    return (
      <DialogForm
        key="confirm"
        title="Confirm your new email"
        description={`We sent a code to ${maskEmail(newEmail)}.`}
        submitLabel="Confirm email"
        onSubmit={confirmNewEmail}
      >
        <SixDigitCodeField autoFocus label="Six-digit code" />
      </DialogForm>
    );
  }

  return (
    <DialogForm
      key="request"
      title="Change your email"
      submitLabel="Send code"
      onSubmit={requestEmailChange}
    >
      <FormTextField name="new_email" label="New email" type="email" autoComplete="email" />
      <CurrentPasswordField />
    </DialogForm>
  );
}

function PasswordRow() {
  async function changePassword(fields: FormData) {
    await apiRequest("POST", "/v1/password/change", {
      password: readField(fields, "password"),
      new_password: readField(fields, "new_password"),
    });
    toast.success("Your password is changed.");
  }

  return (
    <SettingsRow title="Password" description="At least 12 characters.">
      <FormDialog
        trigger={
          <Button size="sm" variant="tertiary">
            Change password
          </Button>
        }
        title="Change your password"
        submitLabel="Change password"
        onSubmit={changePassword}
      >
        <CurrentPasswordField />
        <NewPasswordField />
      </FormDialog>
    </SettingsRow>
  );
}

function DeleteAccountRow() {
  const { logOut } = useAuth();

  async function deleteAccount(fields: FormData) {
    await apiRequest("DELETE", "/v1/account", { password: readField(fields, "password") });

    // Its session has ended, and this also deletes what the browser keeps.
    await logOut();
    toast.success("Your account is deleted.");
  }

  return (
    <SettingsRow title="Delete account" description="With everything saved in it.">
      <FormDialog
        trigger={
          <Button size="sm" variant="danger-soft">
            Delete account
          </Button>
        }
        title="Delete your account?"
        description="You cannot undo this."
        submitLabel="Delete account"
        submitVariant="danger"
        onSubmit={deleteAccount}
      >
        <CurrentPasswordField />
      </FormDialog>
    </SettingsRow>
  );
}

function AuthenticatorAppRow({ account, showRecoveryCodes }: RowProps) {
  const { refreshAccount } = useAuth();

  async function turnOff(fields: FormData) {
    await apiRequest("POST", "/v1/totp/disable", { password: readField(fields, "password") });
    await refreshAccount();
  }

  if (account.totp) {
    return (
      <SettingsRow
        title={
          <>
            Authenticator app
            <Chip size="sm">On</Chip>
          </>
        }
      >
        <FormDialog
          trigger={
            <Button size="sm" variant="tertiary">
              Turn off
            </Button>
          }
          title="Turn off the authenticator app?"
          submitLabel="Turn off"
          submitVariant="danger"
          onSubmit={turnOff}
        >
          <CurrentPasswordField />
        </FormDialog>
      </SettingsRow>
    );
  }

  return (
    <SettingsRow
      title="Authenticator app"
      description="A six-digit code from an app on your phone."
    >
      <Dialog
        trigger={
          <Button size="sm" variant="tertiary">
            Set up app
          </Button>
        }
      >
        {(close) => <AuthenticatorAppForm close={close} showRecoveryCodes={showRecoveryCodes} />}
      </Dialog>
    </SettingsRow>
  );
}

type SecondStepFormProps = FormProps & {
  showRecoveryCodes: ShowRecoveryCodes;
};

function AuthenticatorAppForm({ close, showRecoveryCodes }: SecondStepFormProps) {
  const { refreshAccount } = useAuth();
  const [setupUri, setSetupUri] = useState<string | null>(null);

  async function setUp(fields: FormData) {
    const password = readField(fields, "password");
    const result = await apiRequest<{ uri: string }>("POST", "/v1/totp/setup", { password });
    setSetupUri(result.uri);
  }

  async function turnOn(fields: FormData) {
    const code = readField(fields, "code");
    const result = await apiRequest<RecoveryCodesResult>("POST", "/v1/totp/enable", { code });
    close();
    showRecoveryCodes(result.recovery_codes);
    await refreshAccount();
  }

  if (setupUri !== null) {
    return (
      <DialogForm
        key="turn_on"
        title="Scan the QR code"
        description="Use your authenticator app, or enter the key below in it."
        submitLabel="Turn on"
        onSubmit={turnOn}
      >
        <QRCodeSVG
          className="self-center rounded-xl"
          title="QR code"
          size={176}
          marginSize={3}
          value={setupUri}
        />
        <code className="text-xs break-all">{new URL(setupUri).searchParams.get("secret")}</code>
        <SixDigitCodeField autoFocus label="Code from your authenticator app" />
      </DialogForm>
    );
  }

  return (
    <DialogForm
      key="set_up"
      title="Set up an authenticator app"
      submitLabel="Continue"
      onSubmit={setUp}
    >
      <CurrentPasswordField />
    </DialogForm>
  );
}

function PasskeyRows({ account, showRecoveryCodes }: RowProps) {
  return (
    <>
      <SettingsRow
        title="Passkeys"
        description="Your fingerprint, face or a security key."
      >
        <Dialog
          trigger={
            <Button size="sm" variant="tertiary">
              Add a passkey
            </Button>
          }
        >
          {(close) => <AddPasskeyForm close={close} showRecoveryCodes={showRecoveryCodes} />}
        </Dialog>
      </SettingsRow>
      {account.passkeys.length === 0 ? null : (
        <ul className="flex flex-col gap-2">
          {account.passkeys.map((passkey) => (
            <PasskeyItem key={passkey.id} passkey={passkey} />
          ))}
        </ul>
      )}
    </>
  );
}

function AddPasskeyForm({ close, showRecoveryCodes }: SecondStepFormProps) {
  const { refreshAccount } = useAuth();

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
    close();
    showRecoveryCodes(result.recovery_codes);
    await refreshAccount();
  }

  return (
    <DialogForm title="Add a passkey" submitLabel="Add passkey" onSubmit={addPasskey}>
      <FormTextField
        name="name"
        label="Passkey name"
        description="Such as MacBook."
      />
      <CurrentPasswordField />
    </DialogForm>
  );
}

function PasskeyItem({ passkey }: { passkey: Passkey }) {
  const { refreshAccount } = useAuth();

  async function removePasskey(fields: FormData) {
    const password = readField(fields, "password");
    await apiRequest("DELETE", `/v1/passkeys/${passkey.id}`, { password });
    await refreshAccount();
  }

  return (
    <li className="flex items-center justify-between gap-4 rounded-2xl bg-surface-secondary px-4 py-2 text-sm">
      <span className="min-w-0 break-words">{passkey.name}</span>
      <FormDialog
        trigger={
          <Button size="sm" variant="tertiary" aria-label={`Remove ${passkey.name}`}>
            Remove
          </Button>
        }
        title={`Remove the passkey ${passkey.name}?`}
        submitLabel="Remove passkey"
        submitVariant="danger"
        onSubmit={removePasskey}
      >
        <CurrentPasswordField />
      </FormDialog>
    </li>
  );
}

function RecoveryCodesRow({ account, showRecoveryCodes }: RowProps) {
  const hasSecondStep = account.totp || account.passkeys.length > 0;

  if (!hasSecondStep) {
    return (
      <SettingsRow
        title="Recovery codes"
        description="You get these when you add an authenticator app or a passkey."
      />
    );
  }

  return (
    <SettingsRow
      title="Recovery codes"
      description={`You have ${account.recovery_codes_left} recovery codes left.`}
    >
      <Dialog
        trigger={
          <Button size="sm" variant="tertiary">
            Make new codes
          </Button>
        }
      >
        {(close) => <NewRecoveryCodesForm close={close} showRecoveryCodes={showRecoveryCodes} />}
      </Dialog>
    </SettingsRow>
  );
}

function NewRecoveryCodesForm({ close, showRecoveryCodes }: SecondStepFormProps) {
  const { refreshAccount } = useAuth();

  async function makeNewCodes(fields: FormData) {
    const password = readField(fields, "password");
    const result = await apiRequest<RecoveryCodesResult>("POST", "/v1/recovery_codes", {
      password,
    });
    close();
    showRecoveryCodes(result.recovery_codes);
    await refreshAccount();
  }

  return (
    <DialogForm
      title="Make new recovery codes?"
      description="Your old codes stop working."
      submitLabel="Make new codes"
      onSubmit={makeNewCodes}
    >
      <CurrentPasswordField />
    </DialogForm>
  );
}

type RecoveryCodesModalProps = {
  recoveryCodes: string[];
  onClose: () => void;
};

function RecoveryCodesModal({ recoveryCodes, onClose }: RecoveryCodesModalProps) {
  return (
    <Modal.Backdrop
      className="gray-accent"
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
            <p className="text-pretty">
              Save these now, they are only shown once. Each one logs you in once if you lose
              your authenticator app or passkey.
            </p>
            <Card variant="secondary">
              <ul className="grid gap-x-4 gap-y-1 text-center font-mono text-foreground sm:grid-cols-2">
                {recoveryCodes.map((recoveryCode) => (
                  <li key={recoveryCode}>{recoveryCode}</li>
                ))}
              </ul>
            </Card>
          </Modal.Body>
          <Modal.Footer>
            <Button onPress={onClose}>I saved them</Button>
          </Modal.Footer>
        </Modal.Dialog>
      </Modal.Container>
    </Modal.Backdrop>
  );
}
