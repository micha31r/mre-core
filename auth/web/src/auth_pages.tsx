import { Button, Link, Tabs, toast } from "@heroui/react";
import { startAuthentication } from "@simplewebauthn/browser";
import type { PublicKeyCredentialRequestOptionsJSON } from "@simplewebauthn/browser";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";

import {
  ErrorAlert,
  FormTextField,
  LongCodeField,
  ScreenCard,
  SixDigitCodeField,
  SubmitForm,
  openPage,
  readField,
  useAction,
} from "../../../ui/src";
import { ApiError, apiRequest } from "./api";
import { useAuth } from "./auth_context";
import { readNextAddress, readPageState, useAuthPaths } from "./auth_paths";
import type { AuthPageName } from "./auth_paths";
import { LoadingPage } from "./loading_page";
import { maskEmail } from "./mask_email";
import { NewPasswordField } from "./password_fields";


type LogInResult = {
  session_token: string | null;
  two_factor_token: string | null;
  two_factor_methods: string[];
};

type SecondStep = {
  twoFactorToken: string;
  methods: string[];
};

const cookieNotKeptMessage =
  "You logged in, but this browser did not keep the login cookie. " +
  "Open the site over https, or use another browser.";

/**
 * Shows the page of the login that the address names.
 */
export function AuthPages({ page }: { page: AuthPageName }) {
  const { account, isLoading, basePath, refreshAccount } = useAuth();
  const { openAuthPage } = useAuthPaths();

  // Proves that the password was right, so it is not kept in the browser.
  const [secondStep, setSecondStep] = useState<SecondStep | null>(null);
  const isLoggedIn = account !== null;
  const { email, notice } = readPageState();

  // Loads the app from the start. Without that, going back would close it without asking,
  // also in the middle of a recording.
  useEffect(() => {
    if (isLoggedIn) {
      window.location.replace(readNextAddress(basePath));
    }
  }, [isLoggedIn, basePath]);

  // A browser can drop the login cookie, such as Safari on http://localhost.
  async function finishLogIn() {
    const loadedAccount = await refreshAccount();

    if (loadedAccount === null) {
      throw new Error(cookieNotKeptMessage);
    }
  }

  if (isLoading || isLoggedIn) {
    return <LoadingPage />;
  }

  switch (page) {
    case "login":
      return (
        <LogInPage
          notice={notice}
          onLoggedIn={finishLogIn}
          onSecondStep={(step) => {
            setSecondStep(step);
            openAuthPage("second-step");
          }}
        />
      );
    case "signup":
      return <SignUpPage />;
    case "confirm-email":
      return email === undefined ? <GoTo page="login" /> : <ConfirmEmailPage email={email} />;
    case "second-step":
      return secondStep === null ? (
        <GoTo page="login" />
      ) : (
        <SecondStepPage {...secondStep} onLoggedIn={finishLogIn} />
      );
    case "forgot-password":
      return <ForgotPasswordPage />;
    case "reset-password":
      return email === undefined ? (
        <GoTo page="forgot-password" />
      ) : (
        <ResetPasswordPage email={email} />
      );
  }
}

/**
 * Goes to the page that a step starts with, for someone who opened it by its address.
 */
function GoTo({ page }: { page: AuthPageName }) {
  const { getAuthPath } = useAuthPaths();
  const path = getAuthPath(page);

  useEffect(() => openPage(path, { replaces: true }), [path]);

  return <LoadingPage />;
}

/**
 * Whether people can sign up. The service still refuses sign-ups itself, so a failed check
 * can be ignored.
 */
function useIsSignUpOpen(): boolean {
  const [isSignUpOpen, setIsSignUpOpen] = useState(true);

  useEffect(() => {
    apiRequest<{ open: boolean }>("GET", "/v1/signup")
      .then((signUp) => setIsSignUpOpen(signUp.open))
      .catch(() => undefined);
  }, []);

  return isSignUpOpen;
}

type PageLinkProps = {
  page: AuthPageName;
  children: string;
};

function PageLink({ page, children }: PageLinkProps) {
  const { getAuthPath } = useAuthPaths();

  return (
    <Link className="text-sm" href={getAuthPath(page)}>
      {children}
    </Link>
  );
}

function BackToLogInLink() {
  return <PageLink page="login">Back to log in</PageLink>;
}

type LogInPageProps = {
  notice?: string;
  onLoggedIn: () => Promise<void>;
  onSecondStep: (step: SecondStep) => void;
};

function LogInPage({ notice, onLoggedIn, onSecondStep }: LogInPageProps) {
  const { appName } = useAuth();
  const { openAuthPage } = useAuthPaths();
  const isSignUpOpen = useIsSignUpOpen();

  async function logIn(fields: FormData) {
    const email = readField(fields, "email");
    const password = readField(fields, "password");
    let result: LogInResult;

    try {
      result = await apiRequest<LogInResult>("POST", "/v1/login", { email, password });
    } catch (error) {
      const isEmailUnconfirmed = error instanceof ApiError && error.status === 403;

      if (!isEmailUnconfirmed) {
        throw error;
      }

      openAuthPage("confirm-email", { email });
      return;
    }

    if (result.two_factor_token !== null) {
      onSecondStep({
        twoFactorToken: result.two_factor_token,
        methods: result.two_factor_methods,
      });
      return;
    }

    await onLoggedIn();
  }

  return (
    <ScreenCard
      title={`Log in to ${appName}`}
      description={notice}
      footer={
        isSignUpOpen ? (
          <>
            New here?
            <PageLink page="signup">Create an account</PageLink>
          </>
        ) : (
          "Sign-up is closed."
        )
      }
    >
      <SubmitForm submitLabel="Log in" onSubmit={logIn}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
        <FormTextField
          name="password"
          label="Password"
          type="password"
          autoComplete="current-password"
        />
      </SubmitForm>
      <p className="text-center">
        <PageLink page="forgot-password">Forgot password?</PageLink>
      </p>
    </ScreenCard>
  );
}

function SignUpPage() {
  const { privacyPath } = useAuth();
  const { openAuthPage } = useAuthPaths();
  const isSignUpOpen = useIsSignUpOpen();

  async function signUp(fields: FormData) {
    const email = readField(fields, "email");
    const password = readField(fields, "new_password");
    await apiRequest("POST", "/v1/signup", { email, password });
    openAuthPage("confirm-email", { email });
  }

  if (!isSignUpOpen) {
    return <ScreenCard title="Sign-up is closed" footer={<BackToLogInLink />} />;
  }

  return (
    <ScreenCard title="Create an account" footer={<BackToLogInLink />}>
      <SubmitForm submitLabel="Create account" onSubmit={signUp}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
        <NewPasswordField label="Password" />
      </SubmitForm>
      {privacyPath === undefined ? null : (
        <p className="text-center">
          <Link className="text-sm text-muted" href={privacyPath}>
            Privacy policy
          </Link>
        </p>
      )}
    </ScreenCard>
  );
}

function ConfirmEmailPage({ email }: { email: string }) {
  const { openAuthPage } = useAuthPaths();
  const resending = useAction();
  const [newCodeCount, setNewCodeCount] = useState(0);

  function sendNewCode() {
    resending.run(async () => {
      await apiRequest("POST", "/v1/email/resend", { email });
      setNewCodeCount((count) => count + 1);
      toast("Check your email for a new code.", {
        description: "You can ask once a minute.",
      });
    });
  }

  async function confirmEmail(fields: FormData) {
    const code = readField(fields, "code");
    await apiRequest("POST", "/v1/email/confirm", { email, code });
    openAuthPage("login", { notice: "Your email is confirmed." });
  }

  return (
    <ScreenCard
      title="Confirm your email"
      description={`We sent a code to ${maskEmail(email)}.`}
      footer={<BackToLogInLink />}
    >
      {/* The key empties the form for the new code. */}
      <SubmitForm key={newCodeCount} submitLabel="Confirm email" onSubmit={confirmEmail}>
        <SixDigitCodeField autoFocus label="Six-digit code" />
      </SubmitForm>
      <p className="text-center text-sm text-muted">
        No email yet?{" "}
        <Link className="text-sm" isDisabled={resending.isPending} onPress={sendNewCode}>
          Send a new code
        </Link>
      </p>
      <ErrorAlert error={resending.error} />
    </ScreenCard>
  );
}

type SecondStepPageProps = SecondStep & {
  onLoggedIn: () => Promise<void>;
};

function SecondStepPage({ twoFactorToken, methods, onLoggedIn }: SecondStepPageProps) {
  const hasPasskey = methods.includes("passkey");
  const hasTotp = methods.includes("totp");

  return (
    <ScreenCard title="Second step" footer={<BackToLogInLink />}>
      <Tabs>
        <Tabs.ListContainer>
          <Tabs.List aria-label="Second step">
            {hasPasskey ? (
              <Tabs.Tab id="passkey">
                Passkey
                <Tabs.Indicator />
              </Tabs.Tab>
            ) : null}
            {hasTotp ? (
              <Tabs.Tab id="totp">
                Authenticator
                <Tabs.Indicator />
              </Tabs.Tab>
            ) : null}
            <Tabs.Tab id="recovery_code">
              Recovery
              <Tabs.Indicator />
            </Tabs.Tab>
          </Tabs.List>
        </Tabs.ListContainer>
        {hasPasskey ? (
          <Tabs.Panel className="px-0 pt-4 pb-0" id="passkey">
            <PasskeyLogIn twoFactorToken={twoFactorToken} onLoggedIn={onLoggedIn} />
          </Tabs.Panel>
        ) : null}
        {hasTotp ? (
          <Tabs.Panel className="px-0 pt-4 pb-0" id="totp">
            <CodeLogIn
              path="/v1/login/totp"
              twoFactorToken={twoFactorToken}
              onLoggedIn={onLoggedIn}
            >
              <SixDigitCodeField label="Code from your authenticator app" />
            </CodeLogIn>
          </Tabs.Panel>
        ) : null}
        <Tabs.Panel className="px-0 pt-4 pb-0" id="recovery_code">
          <CodeLogIn
            path="/v1/login/recovery_code"
            twoFactorToken={twoFactorToken}
            onLoggedIn={onLoggedIn}
          >
            <LongCodeField label="One of your recovery codes" />
          </CodeLogIn>
        </Tabs.Panel>
      </Tabs>
    </ScreenCard>
  );
}

type PasskeyLogInProps = {
  twoFactorToken: string;
  onLoggedIn: () => Promise<void>;
};

function PasskeyLogIn({ twoFactorToken, onLoggedIn }: PasskeyLogInProps) {
  const loggingIn = useAction();

  function logInWithPasskey() {
    loggingIn.run(async () => {
      const optionsJSON = await apiRequest<PublicKeyCredentialRequestOptionsJSON>(
        "POST",
        "/v1/login/passkey/start",
        { two_factor_token: twoFactorToken },
      );
      const credential = await startAuthentication({ optionsJSON });
      await apiRequest("POST", "/v1/login/passkey/finish", {
        two_factor_token: twoFactorToken,
        credential,
      });
      await onLoggedIn();
    });
  }

  return (
    <div className="flex flex-col gap-4">
      <ErrorAlert error={loggingIn.error} />
      <Button fullWidth isPending={loggingIn.isPending} onPress={logInWithPasskey}>
        Use your passkey
      </Button>
    </div>
  );
}

type CodeLogInProps = {
  path: string;
  twoFactorToken: string;
  onLoggedIn: () => Promise<void>;
  children: ReactNode;
};

function CodeLogIn({ path, twoFactorToken, onLoggedIn, children }: CodeLogInProps) {
  async function logInWithCode(fields: FormData) {
    await apiRequest("POST", path, {
      two_factor_token: twoFactorToken,
      code: readField(fields, "code"),
    });
    await onLoggedIn();
  }

  return (
    <SubmitForm submitLabel="Log in" onSubmit={logInWithCode}>
      {children}
    </SubmitForm>
  );
}

function ForgotPasswordPage() {
  const { openAuthPage } = useAuthPaths();

  async function sendCode(fields: FormData) {
    const email = readField(fields, "email");
    await apiRequest("POST", "/v1/password/forgot", { email });
    openAuthPage("reset-password", { email });
  }

  return (
    <ScreenCard
      title="Reset your password"
      description="We will email you a code."
      footer={<BackToLogInLink />}
    >
      <SubmitForm submitLabel="Send code" onSubmit={sendCode}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
      </SubmitForm>
    </ScreenCard>
  );
}

function ResetPasswordPage({ email }: { email: string }) {
  const { openAuthPage } = useAuthPaths();

  async function resetPassword(fields: FormData) {
    await apiRequest("POST", "/v1/password/reset", {
      email,
      code: readField(fields, "code"),
      new_password: readField(fields, "new_password"),
    });
    openAuthPage("login", { notice: "Your password is changed." });
  }

  return (
    <ScreenCard
      title="Set a new password"
      description={`Check ${maskEmail(email)} for a code.`}
      footer={<BackToLogInLink />}
    >
      <SubmitForm submitLabel="Set password" onSubmit={resetPassword}>
        <LongCodeField autoFocus label="Code" />
        <NewPasswordField />
      </SubmitForm>
    </ScreenCard>
  );
}
