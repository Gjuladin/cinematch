import { useFocusEffect } from '@react-navigation/native';
import { useCallback, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { getLibrary, getRecommendations, getWatchlist } from './api';
import FilmGrid from './FilmGrid';
import { useAuth } from './auth-context';
import { theme } from './theme';

const SOURCES = {
  discover: { load: () => getRecommendations(30), empty: 'Rate a few films and picks appear here.' },
  watchlist: { load: () => getWatchlist(), empty: 'Nothing on your watchlist yet.' },
  library: { load: () => getLibrary('all', 1), empty: 'Your library is empty.' },
};

export default function FilmListScreen({ navigation, route }) {
  const { mode, subtitle } = route.params;
  const { onAuthError } = useAuth();
  const [films, setFilms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  const load = useCallback(async (isRefresh) => {
    if (isRefresh) setRefreshing(true);
    setError(null);
    try {
      const data = await SOURCES[mode].load();
      setFilms(data.films);
    } catch (caught) {
      if (!onAuthError(caught)) setError(caught.message);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [mode, onAuthError]);

  // Re-reading on focus is what keeps the list current: rating a film on the detail screen or
  // adding one from another tab shows up here as soon as this tab comes back into view, with
  // no restart. Pull-to-refresh covers changes made on the web app in the meantime.
  useFocusEffect(useCallback(() => { load(false); }, [load]));

  return (
    <View style={styles.page}>
      {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
      <FilmGrid
        films={films}
        loading={loading}
        refreshing={refreshing}
        error={error}
        empty={SOURCES[mode].empty}
        onOpen={(film) => navigation.navigate('Film', { title: film.title, year: film.year })}
        onRefresh={(caught) => {
          if (caught && onAuthError(caught)) return;
          load(true);
        }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: theme.bg },
  subtitle: {
    color: theme.text2, fontSize: 12.5, paddingHorizontal: 16, paddingTop: 10, paddingBottom: 2,
  },
});
