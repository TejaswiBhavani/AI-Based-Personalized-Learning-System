import {
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  signOut,
  sendPasswordResetEmail,
  onAuthStateChanged,
  updateProfile,
  User,
  UserCredential,
  NextOrObserver,
} from "firebase/auth";
import { auth } from "./config";

/**
 * Firebase Authentication service.
 * All auth operations are centralised here so that adding new providers
 * (e.g. Google, GitHub) in the future only requires changes in this file.
 */

/** Register a new user with email and password. */
export const registerUser = (
  email: string,
  password: string
): Promise<UserCredential> => {
  return createUserWithEmailAndPassword(auth, email, password);
};

/** Sign an existing user in with email and password. */
export const signInUser = (
  email: string,
  password: string
): Promise<UserCredential> => {
  return signInWithEmailAndPassword(auth, email, password);
};

/** Sign the current user out and clear the session. */
export const signOutUser = (): Promise<void> => {
  return signOut(auth);
};

/** Send a password-reset email to the given address. */
export const sendPasswordReset = (email: string): Promise<void> => {
  return sendPasswordResetEmail(auth, email);
};

/** Update the Firebase display name on the current user's profile. */
export const updateUserDisplayName = (name: string): Promise<void> => {
  if (!auth.currentUser) return Promise.reject(new Error("No user signed in"));
  return updateProfile(auth.currentUser, { displayName: name });
};

/**
 * Subscribe to auth state changes.
 * Returns an unsubscribe function — call it in useEffect cleanup.
 */
export const onAuthStateChange = (callback: NextOrObserver<User>) => {
  return onAuthStateChanged(auth, callback);
};

export type { User, UserCredential };
