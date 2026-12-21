import Ionicons from '@expo/vector-icons/Ionicons';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, StatusBar, StyleSheet, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { getProfile, isAuthError, loadToken, signOut as signOutRequest } from './api';
import AccountScreen from './AccountScreen';
import AuthScreen from './AuthScreen';
import FilmListScreen from './FilmListScreen';
import FilmScreen from './FilmScreen';
import SearchScreen from './SearchScreen';
import { AuthContext } from './auth-context';
import { theme } from './theme';

const Tab = createBottomTabNavigator();
const Stack = createNativeStackNavigator();

const screenOptions = {
  headerStyle: { backgroundColor: theme.bg },
  headerTitleStyle: { color: theme.text, fontSize: 17 },
  headerShadowVisible: false,
  contentStyle: { backgroundColor: theme.bg },
};

// Each tab is its own stack so the film page pushes on top of the list it was opened from,
// and the tab bar stays put underneath.
function filmStack(name, title, params) {
  return function Films() {
    return (
      <Stack.Navigator screenOptions={screenOptions}>
        <Stack.Screen name={name} component={FilmListScreen} options={{ title }} initialParams={params} />
        <Stack.Screen
          name="Film"
          component={FilmScreen}
          options={{ title: '', headerBackTitle: 'Back' }}
        />
      </Stack.Navigator>
    );
  };
}

const DiscoverStack = filmStack('Discover', 'Discover', {
  mode: 'discover', subtitle: 'Ranked by how close each film is to your taste.',
});
const WatchlistStack = filmStack('Watchlist', 'Watchlist', { mode: 'watchlist' });
const LibraryStack = filmStack('Library', 'My movies', { mode: 'library' });

// Account gets a stack too, so every tab has the same header and the same safe area.
function AccountStack() {
  return (
    <Stack.Navigator screenOptions={screenOptions}>
      <Stack.Screen name="AccountHome" component={AccountScreen} options={{ title: 'Account' }} />
    </Stack.Navigator>
  );
}

function SearchStack() {
  return (
    <Stack.Navigator screenOptions={screenOptions}>
      <Stack.Screen name="SearchFilms" component={SearchScreen} options={{ title: 'Search' }} />
      <Stack.Screen name="Film" component={FilmScreen} options={{ title: '', headerBackTitle: 'Back' }} />
    </Stack.Navigator>
  );
}

const ICONS = {
  DiscoverTab: ['sparkles', 'sparkles-outline'],
  SearchTab: ['search', 'search-outline'],
  WatchlistTab: ['bookmark', 'bookmark-outline'],
  LibraryTab: ['albums', 'albums-outline'],
  AccountTab: ['person-circle', 'person-circle-outline'],
};

function AppTabs() {
  return (
    <Tab.Navigator
      screenOptions={({ route }) => ({
        headerShown: false,
        tabBarActiveTintColor: theme.blue,
        tabBarInactiveTintColor: theme.text3,
        tabBarStyle: { backgroundColor: theme.bg, borderTopColor: theme.line },
        tabBarLabelStyle: { fontSize: 11 },
        tabBarIcon: ({ focused, color, size }) => {
          const [active, inactive] = ICONS[route.name];
          return <Ionicons name={focused ? active : inactive} size={size} color={color} />;
        },
      })}
    >
      <Tab.Screen name="DiscoverTab" component={DiscoverStack} options={{ title: 'Discover' }} />
      <Tab.Screen name="SearchTab" component={SearchStack} options={{ title: 'Search' }} />
      <Tab.Screen name="WatchlistTab" component={WatchlistStack} options={{ title: 'Watchlist' }} />
      <Tab.Screen name="LibraryTab" component={LibraryStack} options={{ title: 'My movies' }} />
      <Tab.Screen name="AccountTab" component={AccountStack} options={{ title: 'Account' }} />
    </Tab.Navigator>
  );
}

function AuthStack({ onDone }) {
  return (
    <Stack.Navigator screenOptions={{ headerShown: false }}>
      <Stack.Screen name="SignIn">
        {() => <AuthScreen onDone={onDone} />}
      </Stack.Screen>
    </Stack.Navigator>
  );
}

export default function App() {
  const [session, setSession] = useState({ state: 'loading', username: null });

  useEffect(() => {
    // A stored token only proves the app was signed in once; the server decides whether it
    // is still valid, so the splash waits for that answer before showing protected screens.
    loadToken().then(async (stored) => {
      if (!stored) {
        setSession({ state: 'out', username: null });
        return;
      }
      try {
        const profile = await getProfile();
        setSession({ state: 'in', username: profile.username });
      } catch (caught) {
        setSession({ state: 'out', username: null });
      }
    });
  }, []);

  const signOut = useCallback(async () => {
    await signOutRequest();
    setSession({ state: 'out', username: null });
  }, []);

  // Any screen can report a rejected token; the navigator then has no protected screen in it.
  const onAuthError = useCallback((caught) => {
    if (caught && isAuthError(caught)) {
      setSession({ state: 'out', username: null });
      return true;
    }
    return false;
  }, []);

  const auth = useMemo(
    () => ({ username: session.username, signOut, onAuthError }),
    [session.username, signOut, onAuthError],
  );

  if (session.state === 'loading') {
    return (
      <SafeAreaProvider>
        <View style={styles.splash}><ActivityIndicator color={theme.blue} /></View>
      </SafeAreaProvider>
    );
  }

  return (
    <AuthContext.Provider value={auth}>
      <SafeAreaProvider>
        <StatusBar barStyle="dark-content" />
        <NavigationContainer>
          {/* Route protection: while signed out the tab navigator is not rendered at all, so
              no protected screen exists to navigate to, by deep link or otherwise. */}
          {session.state === 'in' ? (
            <AppTabs />
          ) : (
            <AuthStack onDone={(username) => setSession({ state: 'in', username })} />
          )}
        </NavigationContainer>
      </SafeAreaProvider>
    </AuthContext.Provider>
  );
}

const styles = StyleSheet.create({
  splash: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: theme.bg },
});
