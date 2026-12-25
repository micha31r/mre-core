import { Button, Link, Tabs, toast } from "@heroui/react";
import { startAuthentication } from "@simplewebauthn/browser";
import type { PublicKeyCredentialRequestOptionsJSON } from "@simplewebauthn/browser";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";

import { ApiError, apiRequest } from "./api";
import { useAuth } from "./auth_context";
import {
  ErrorAlert,
  FormTextField,
  NewPasswordField,
  SixDigitCodeField,
  SubmitForm,
  readField,
  useAction,
} from "./form_helpers";
import { ScreenCard } from "./screen_card";


type Screen =
  | { name: "log_in"; notice: string | null }
  | { name: "sign_up" }
  | { name: "confirm_email"; email: string }
  | { name: "second_step"; twoFactorToken: string; methods: string[] }
  | { name: "forgot_password" }
  | { name: "reset_password"; email: string };

type ShowScreen = (screen: Screen) => void;

type LogInResult = {
  session_token: string | null;
  two_factor_token: string | null;
  two_factor_methods: string[];
};

const cookieNotKeptMessage =
  "You logged in, but this browser did not keep the login cookie. " +
  "Open the site over https, or use another browser.";

const logInScreen: Screen = {
  name: "log_in",
  notice: null,
};

export function AuthScreens() {
  const { refreshAccount } = useAuth();
  const [screen, setScreen] = useState<Screen>(logInScreen);

  // A browser can drop the login cookie, such as Safari on http://localhost.
  async function finishLogIn() {
    const account = await refreshAccount();

    if (account === null) {
      throw new Error(cookieNotKeptMessage);
    }
  }

  if (screen.name === "sign_up") {
    return <SignUpScreen showScreen={setScreen} />;
  }

  if (screen.name === "confirm_email") {
    return <ConfirmEmailScreen email={screen.email} showScreen={setScreen} />;
  }

  if (screen.name === "second_step") {
    return (
      <SecondStepScreen
        twoFactorToken={screen.twoFactorToken}
        methods={screen.methods}
        showScreen={setScreen}
        onLoggedIn={finishLogIn}
      />
    );
  }

  if (screen.name === "forgot_password") {
    return <ForgotPasswordScreen showScreen={setScreen} />;
  }

  if (screen.name === "reset_password") {
    return <ResetPasswordScreen email={screen.email} showScreen={setScreen} />;
  }

  return <LogInScreen notice={screen.notice} showScreen={setScreen} onLoggedIn={finishLogIn} />;
}

function BackToLogInLink({ showScreen }: { showScreen: ShowScreen }) {
  return (
    <Link className="text-sm" onPress={() => showScreen(logInScreen)}>
      Back to log in
    </Link>
  );
}

type LogInScreenProps = {
  notice: string | null;
  showScreen: ShowScreen;
  onLoggedIn: () => Promise<void>;
};

function LogInScreen({ notice, showScreen, onLoggedIn }: LogInScreenProps) {
  const { appName } = useAuth();
  const [isSignUpOpen, setIsSignUpOpen] = useState(true);

  useEffect(() => {
    // The service still refuses sign-ups itself, so a failed check can be ignored.
    apiRequest<{ open: boolean }>("GET", "/v1/signup")
      .then((signUp) => setIsSignUpOpen(signUp.open))
      .catch(() => undefined);
  }, []);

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

      showScreen({ name: "confirm_email", email });
      return;
    }

    if (result.two_factor_token !== null) {
      showScreen({
        name: "second_step",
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
      description={notice ?? undefined}
      footer={
        isSignUpOpen ? (
          <>
            New here?
            <Link className="text-sm" onPress={() => showScreen({ name: "sign_up" })}>
              Create an account
            </Link>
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
      <Link
        className="self-center text-sm"
        onPress={() => showScreen({ name: "forgot_password" })}
      >
        Forgot password?
      </Link>
    </ScreenCard>
  );
}

function SignUpScreen({ showScreen }: { showScreen: ShowScreen }) {
  async function signUp(fields: FormData) {
    const email = readField(fields, "email");
    const password = readField(fields, "new_password");
    await apiRequest("POST", "/v1/signup", { email, password });
    showScreen({ name: "confirm_email", email });
  }

  return (
    <ScreenCard
      title="Create an account"
      footer={<BackToLogInLink showScreen={showScreen} />}
    >
      <SubmitForm submitLabel="Create account" onSubmit={signUp}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
        <NewPasswordField label="Password" />
      </SubmitForm>
    </ScreenCard>
  );
}

type ConfirmEmailScreenProps = {
  email: string;
  showScreen: ShowScreen;
};

function ConfirmEmailScreen({ email, showScreen }: ConfirmEmailScreenProps) {
  const resending = useAction();
  const [newCodeCount, setNewCodeCount] = useState(0);

  function sendNewCode() {
    resending.run(async () => {
      await apiRequest("POST", "/v1/email/resend", { email });
      setNewCodeCount((count) => count + 1);
      toast("If a new code can be sent, it is on its way.", {
        description: "Codes go out at most once a minute and 5 times a day.",
      });
    });
  }

  async function confirmEmail(fields: FormData) {
    const code = readField(fields, "code");
    await apiRequest("POST", "/v1/email/confirm", { email, code });
    showScreen({ name: "log_in", notice: "Your email is confirmed. Log in to continue." });
  }

  return (
    <ScreenCard
      title="Confirm your email"
      description={`We sent a six-digit code to ${email}.`}
      footer={<BackToLogInLink showScreen={showScreen} />}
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

type SecondStepScreenProps = {
  twoFactorToken: string;
  methods: string[];
  showScreen: ShowScreen;
  onLoggedIn: () => Promise<void>;
};

function SecondStepScreen({
  twoFactorToken,
  methods,
  showScreen,
  onLoggedIn,
}: SecondStepScreenProps) {
  const hasPasskey = methods.includes("passkey");
  const hasTotp = methods.includes("totp");

  return (
    <ScreenCard
      title="Second step"
      description="Finish logging in with one of these."
      footer={<BackToLogInLink showScreen={showScreen} />}
    >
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
              Recovery code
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
            <FormTextField
              name="code"
              label="One of your saved recovery codes"
              autoComplete="one-time-code"
            />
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

function ForgotPasswordScreen({ showScreen }: { showScreen: ShowScreen }) {
  async function sendCode(fields: FormData) {
    const email = readField(fields, "email");
    await apiRequest("POST", "/v1/password/forgot", { email });
    showScreen({ name: "reset_password", email });
  }

  return (
    <ScreenCard
      title="Reset your password"
      description="We will email you a code to set a new password."
      footer={<BackToLogInLink showScreen={showScreen} />}
    >
      <SubmitForm submitLabel="Send code" onSubmit={sendCode}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
      </SubmitForm>
    </ScreenCard>
  );
}

type ResetPasswordScreenProps = {
  email: string;
  showScreen: ShowScreen;
};

function ResetPasswordScreen({ email, showScreen }: ResetPasswordScreenProps) {
  async function resetPassword(fields: FormData) {
    await apiRequest("POST", "/v1/password/reset", {
      email,
      code: readField(fields, "code"),
      new_password: readField(fields, "new_password"),
    });
    showScreen({ name: "log_in", notice: "Your password is changed. Log in with it." });
  }

  return (
    <ScreenCard
      title="Set a new password"
      description={
        `If ${email} has an account, we sent it a code. ` +
        "Use the newest one, which works for a day."
      }
      footer={<BackToLogInLink showScreen={showScreen} />}
    >
      <SubmitForm submitLabel="Set password" onSubmit={resetPassword}>
        <FormTextField name="code" label="Code from the email" autoComplete="one-time-code" />
        <NewPasswordField />
      </SubmitForm>
    </ScreenCard>
  );
}
