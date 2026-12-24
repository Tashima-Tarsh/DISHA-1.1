import { SignInButton, SignedIn, SignedOut, UserButton, useUser } from "@clerk/clerk-react";

export function ClerkAuthControls() {
  return (
    <div className="clerk-bar">
      <SignedOut>
        <SignInButton mode="modal">
          <button type="button" className="btn small primary">Sign in</button>
        </SignInButton>
      </SignedOut>
      <SignedIn>
        <UserButton
          appearance={{
            elements: {
              avatarBox: { width: 30, height: 30 },
            },
          }}
        />
      </SignedIn>
    </div>
  );
}

export function CoachGreeting() {
  const { isSignedIn, user } = useUser();
  if (!isSignedIn || !user) return null;
  const name = user.firstName || user.username || user.primaryEmailAddress?.emailAddress || "Coach";
  return (
    <div className="notice mb-lg">
      Signed in as <strong>{name}</strong> · Evidence-led matchday & Grand League research workspace active.
    </div>
  );
}
