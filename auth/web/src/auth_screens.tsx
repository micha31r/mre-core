import { Button, Tabs } from "@heroui/react";
import { startAuthentication } from "@simplewebauthn/browser";
import type { PublicKeyCredentialRequestOptionsJSON } from "@simplewebauthn/browser";
import { useEffect, useState } from "react";

import { ApiError, apiRequest } from "./api";
import { useAuth } from "./auth_context";
import {
  EmailCodeField,
  ErrorAlert,
  FormTextField,
  NewPasswordField,
  SubmitForm,
  SuccessAlert,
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

function BackToLogInButton({ showScreen }: { showScreen: ShowScreen }) {
  return (
    <Button variant="ghost" onPress={() => showScreen(logInScreen)}>
      Back to log in
    </Button>
  );
}

type LogInScreenProps = {
  notice: string | null;
  showScreen: ShowScreen;
  onLoggedIn: () => Promise<void>;
};

function LogInScreen({ notice, showScreen, onLoggedIn }: LogInScreenProps) {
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
    <ScreenCard title="Log in">
      <SuccessAlert message={notice} />
      <SubmitForm submitLabel="Log in" onSubmit={logIn}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
        <FormTextField
          name="password"
          label="Password"
          type="password"
          autoComplete="current-password"
        />
      </SubmitForm>
      <div className="flex flex-wrap gap-2">
        <Button
          variant="ghost"
          isDisabled={!isSignUpOpen}
          onPress={() => showScreen({ name: "sign_up" })}
        >
          {isSignUpOpen ? "Create an account" : "Sign-up is closed"}
        </Button>
        <Button variant="ghost" onPress={() => showScreen({ name: "forgot_password" })}>
          Forgot password?
        </Button>
      </div>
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
    <ScreenCard title="Create an account">
      <SubmitForm submitLabel="Create account" onSubmit={signUp}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
        <NewPasswordField label="Password" />
      </SubmitForm>
      <BackToLogInButton showScreen={showScreen} />
    </ScreenCard>
  );
}

type ConfirmEmailScreenProps = {
  email: string;
  showScreen: ShowScreen;
};

function ConfirmEmailScreen({ email, showScreen }: ConfirmEmailScreenProps) {
  const resending = useAction();
  const [resendNotice, setResendNotice] = useState<string | null>(null);

  function sendNewCode() {
    setResendNotice(null);

    resending.run(async () => {
      await apiRequest("POST", "/v1/email/resend", { email });
      setResendNotice(
        "If a new code can be sent, it is on its way. " +
          "Codes go out at most once a minute and 5 times a day.",
      );
    });
  }

  async function confirmEmail(fields: FormData) {
    const code = readField(fields, "code");
    await apiRequest("POST", "/v1/email/confirm", { email, code });
    showScreen({ name: "log_in", notice: "Your email is confirmed. Log in to continue." });
  }

  return (
    <ScreenCard title="Confirm your email" description={`We sent a six-digit code to ${email}.`}>
      <SubmitForm submitLabel="Confirm email" onSubmit={confirmEmail}>
        <EmailCodeField />
      </SubmitForm>
      <ErrorAlert error={resending.error} />
      <SuccessAlert message={resendNotice} />
      <div className="flex flex-wrap gap-2">
        <Button variant="ghost" isPending={resending.isPending} onPress={sendNewCode}>
          Send a new code
        </Button>
        <BackToLogInButton showScreen={showScreen} />
      </div>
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
    <ScreenCard title="Second step" description="Finish logging in with one of these.">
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
                Authenticator app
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
          <Tabs.Panel className="pt-4" id="passkey">
            <PasskeyLogIn twoFactorToken={twoFactorToken} onLoggedIn={onLoggedIn} />
          </Tabs.Panel>
        ) : null}
        {hasTotp ? (
          <Tabs.Panel className="pt-4" id="totp">
            <CodeLogIn
              path="/v1/login/totp"
              label="Code from your authenticator app"
              twoFactorToken={twoFactorToken}
              onLoggedIn={onLoggedIn}
            />
          </Tabs.Panel>
        ) : null}
        <Tabs.Panel className="pt-4" id="recovery_code">
          <CodeLogIn
            path="/v1/login/recovery_code"
            label="One of your saved recovery codes"
            twoFactorToken={twoFactorToken}
            onLoggedIn={onLoggedIn}
          />
        </Tabs.Panel>
      </Tabs>
      <BackToLogInButton showScreen={showScreen} />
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
      <Button isPending={loggingIn.isPending} onPress={logInWithPasskey}>
        Use your passkey
      </Button>
    </div>
  );
}

type CodeLogInProps = {
  path: string;
  label: string;
  twoFactorToken: string;
  onLoggedIn: () => Promise<void>;
};

function CodeLogIn({ path, label, twoFactorToken, onLoggedIn }: CodeLogInProps) {
  async function logInWithCode(fields: FormData) {
    await apiRequest("POST", path, {
      two_factor_token: twoFactorToken,
      code: readField(fields, "code"),
    });
    await onLoggedIn();
  }

  return (
    <SubmitForm submitLabel="Log in" onSubmit={logInWithCode}>
      <FormTextField name="code" label={label} autoComplete="one-time-code" />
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
    >
      <SubmitForm submitLabel="Send code" onSubmit={sendCode}>
        <FormTextField name="email" label="Email" type="email" autoComplete="email" />
      </SubmitForm>
      <BackToLogInButton showScreen={showScreen} />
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
    >
      <SubmitForm submitLabel="Set password" onSubmit={resetPassword}>
        <FormTextField name="code" label="Code from the email" autoComplete="one-time-code" />
        <NewPasswordField />
      </SubmitForm>
      <BackToLogInButton showScreen={showScreen} />
    </ScreenCard>
  );
}
