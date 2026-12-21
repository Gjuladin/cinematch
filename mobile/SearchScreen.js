import Ionicons from '@expo/vector-icons/Ionicons';
import { useEffect, useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import { search } from './api';
import FilmGrid from './FilmGrid';
import { useAuth } from './auth-context';
import { theme } from './theme';

export default function SearchScreen({ navigation }) {
  const { onAuthError } = useAuth();
  const [query, setQuery] = useState('');
  const [films, setFilms] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    const text = query.trim();
    if (!text) {
      setFilms([]);
      setLoading(false);
      return undefined;
    }
    let cancelled = false;
    setLoading(true);
    // Waiting out the typing keeps one request per pause instead of one per keystroke.
    const timer = setTimeout(() => {
      search(text)
        .then((data) => { if (!cancelled) setFilms(data.films); })
        .catch((caught) => { if (!cancelled && !onAuthError(caught)) setError(caught.message); })
        .finally(() => { if (!cancelled) setLoading(false); });
    }, 350);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [query, onAuthError]);

  return (
    <View style={styles.page}>
      <View style={styles.field}>
        <Ionicons name="search" size={17} color={theme.text3} />
        <TextInput
          style={styles.input}
          value={query}
          onChangeText={setQuery}
          placeholder="Search any film to rate it or add it"
          placeholderTextColor={theme.text3}
          autoCapitalize="none"
          autoCorrect={false}
          clearButtonMode="while-editing"
        />
      </View>

      {query.trim() ? (
        <FilmGrid
          films={films}
          loading={loading}
          error={error}
          empty="No films match that search."
          onOpen={(film) => navigation.navigate('Film', { title: film.title, year: film.year })}
          onRefresh={() => setQuery((value) => `${value}`)}
        />
      ) : (
        <View style={styles.hint}>
          <Ionicons name="film-outline" size={30} color={theme.text3} />
          <Text style={styles.hintText}>
            Search your catalogue and TMDB, then add anything to your watchlist or rate it.
          </Text>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: theme.bg },
  field: {
    flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: theme.bg2,
    borderRadius: 980, paddingHorizontal: 14, marginHorizontal: 16, marginTop: 10,
  },
  input: { flex: 1, paddingVertical: 11, fontSize: 15, color: theme.text },
  hint: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 40, gap: 12 },
  hintText: { color: theme.text2, fontSize: 13.5, textAlign: 'center', lineHeight: 20 },
});
