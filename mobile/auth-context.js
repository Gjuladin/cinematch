import { createContext, useContext } from 'react';

// Screens need three things from the session: who is signed in, a way to sign out, and a way
// to report that the server rejected the token so the app can drop back to the login screen.
export const AuthContext = createContext({
  username: null,
  signOut: async () => {},
  onAuthError: () => false,
});

export const useAuth = () => useContext(AuthContext);
