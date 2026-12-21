import Constants from 'expo-constants';
import * as SecureStore from 'expo-secure-store';

// Where the phone finds the Python service. The phone is not the machine running it, so
// localhost would point at the phone itself, and a hardcoded address breaks whenever the
// router hands out a new one. Expo knows the address the phone loaded this bundle from,
// which is by definition one the phone can reach.
//
// hostUri is the supported source. NativeModules.SourceCode is the old one and is absent on
// the New Architecture, which is how this silently fell back to localhost on a real device
// while still working in the simulator, where localhost is the computer.
function devHost() {
  const hostUri =
    (Constants.expoConfig && Constants.expoConfig.hostUri) ||
    (Constants.expoGoConfig && Constants.expoGoConfig.debuggerHost) ||
    (Constants.manifest2 &&
      Constants.manifest2.extra &&
      Constants.manifest2.extra.expoGo &&
      Constants.manifest2.extra.expoGo.debuggerHost);
  if (hostUri) {
    return hostUri.split('://').pop().split(/[:/]/)[0];
  }
  return 'localhost';
}

const TOKEN_KEY = 'cinematch-session';

export const HOST = devHost();
export const API = `http://${HOST}:8000`;
console.log(`[CineMatch] talking to ${API}`);
// The session token, held in memory for requests and in the keychain between launches, so
// signing in survives closing the app the way "remember me" does on the web.
let token = null;

export async function loadToken() {
  if (token === null) {
    token = (await SecureStore.getItemAsync(TOKEN_KEY)) || '';
  }
  return token || null;
}

async function setToken(value) {
  token = value || '';
  if (value) {
    await SecureStore.setItemAsync(TOKEN_KEY, value);
  } else {
    await SecureStore.deleteItemAsync(TOKEN_KEY);
  }
}

class HttpError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

export const isAuthError = (error) => error instanceof HttpError && error.status === 401;

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const response = await fetch(`${API}${path}`, { ...options, headers });
  if (!response.ok) {
    let detail = `${response.status}`;
    try {
      const body = await response.json();
      if (body && body.detail) detail = body.detail;
    } catch (ignored) {
      detail = `${response.status} ${response.statusText}`;
    }
    throw new HttpError(response.status, detail);
  }
  return response.json();
}

const get = (path) => request(path);

async function credentials(path, username, password) {
  const result = await request(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  await setToken(result.token);
  return result;
}

export const signIn = (username, password) => credentials('/api/login', username, password);
export const signUp = (username, password) => credentials('/api/register', username, password);

export async function signOut() {
  try {
    await request('/api/logout', { method: 'POST' });
  } catch (ignored) {
    // The token is being thrown away either way; a failed call must not strand the user.
  }
  await setToken('');
}

export const getProfile = () => get('/api/profile');
export const getRecommendations = (limit = 30) => get(`/api/recommendations?limit=${limit}`);
export const getWatchlist = () => get('/api/watchlist?limit=60');
export const getLibrary = (view, page) => get(`/api/library?view=${view}&page=${page}&size=40`);
export const search = (query) => get(`/api/search?q=${encodeURIComponent(query)}&limit=20`);
export const getFilm = (title, year) =>
  get(`/api/film?title=${encodeURIComponent(title)}&year=${year}`);

export const editLibrary = (title, year, action, rating) =>
  request('/api/library', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, year, action, rating }),
  });
