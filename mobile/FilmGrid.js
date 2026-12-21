import Ionicons from '@expo/vector-icons/Ionicons';
import {
  ActivityIndicator, FlatList, Image, Pressable, RefreshControl, StyleSheet, Text, View,
} from 'react-native';

import { editLibrary } from './api';
import { theme } from './theme';

function Card({ film, onOpen, onChanged }) {
  const chip = film.rating !== null ? `You rated ${film.rating}/5`
    : film.watched ? 'Watched'
      : film.watchlist ? 'Watchlist' : null;

  // Add and remove straight from the list, so the list itself manages the items rather than
  // only linking to a screen that does.
  const act = async (action) => {
    try {
      await editLibrary(film.title, film.year, action);
      onChanged();
    } catch (caught) {
      onChanged(caught);
    }
  };

  return (
    <View style={styles.card}>
      <Pressable onPress={() => onOpen(film)}>
        {film.poster ? (
          <Image source={{ uri: film.poster }} style={styles.poster} />
        ) : (
          <View style={[styles.poster, styles.posterEmpty]}>
            <Text style={styles.posterEmptyText} numberOfLines={3}>{film.title}</Text>
          </View>
        )}
      </Pressable>

      <View style={styles.body}>
        <Pressable onPress={() => onOpen(film)}>
          <Text style={styles.title} numberOfLines={2}>{film.title}</Text>
          <Text style={styles.meta}>{film.year || ''}</Text>
        </Pressable>

        {film.score !== null ? (
          <View style={styles.scoreRow}>
            <View style={styles.track}>
              <View style={[styles.fill, { width: `${Math.max(2, film.score)}%` }]} />
            </View>
            <Text style={styles.scoreText}>{Math.round(film.score)}%</Text>
          </View>
        ) : null}

        {chip ? (
          <View style={[styles.chip, film.rating !== null && styles.chipRated]}>
            <Text style={[styles.chipText, film.rating !== null && styles.chipTextRated]}>
              {chip}
            </Text>
          </View>
        ) : null}

        {film.watched ? null : (
          <Pressable
            style={styles.action}
            onPress={() => act(film.watchlist ? 'remove' : 'watchlist')}
            hitSlop={6}
          >
            <Ionicons
              name={film.watchlist ? 'trash-outline' : 'add'}
              size={14}
              color={film.watchlist ? '#c0392b' : theme.blue}
            />
            <Text style={[styles.actionText, film.watchlist && styles.actionTextRemove]}>
              {film.watchlist ? 'Remove' : 'Watchlist'}
            </Text>
          </Pressable>
        )}
      </View>
    </View>
  );
}

export default function FilmGrid({ films, loading, refreshing, error, onOpen, onRefresh, empty }) {
  if (loading) {
    return <View style={styles.centre}><ActivityIndicator color={theme.blue} /></View>;
  }
  if (error) {
    return (
      <View style={styles.centre}>
        <Ionicons name="cloud-offline-outline" size={30} color={theme.text3} />
        <Text style={styles.error}>{error}</Text>
        <Pressable style={styles.retry} onPress={() => onRefresh()}>
          <Text style={styles.retryText}>Try again</Text>
        </Pressable>
      </View>
    );
  }
  return (
    <FlatList
      data={films}
      keyExtractor={(film) => `${film.title}|${film.year}`}
      numColumns={2}
      columnWrapperStyle={styles.column}
      contentContainerStyle={styles.list}
      renderItem={({ item }) => (
        <Card film={item} onOpen={onOpen} onChanged={onRefresh} />
      )}
      refreshControl={
        <RefreshControl refreshing={Boolean(refreshing)} onRefresh={onRefresh} tintColor={theme.blue} />
      }
      ListEmptyComponent={<Text style={styles.empty}>{empty || 'No films here.'}</Text>}
    />
  );
}

const styles = StyleSheet.create({
  list: { padding: 12, paddingBottom: 30 },
  column: { gap: 12 },
  card: {
    flex: 1, maxWidth: '49%', borderWidth: 1, borderColor: theme.line, borderRadius: theme.radius,
    overflow: 'hidden', marginBottom: 12, backgroundColor: theme.bg,
  },
  poster: { width: '100%', aspectRatio: 2 / 3, backgroundColor: theme.bg2 },
  posterEmpty: { alignItems: 'center', justifyContent: 'flex-end', padding: 10 },
  posterEmptyText: { color: theme.text3, fontSize: 12 },
  body: { padding: 10, gap: 3 },
  title: { color: theme.text, fontSize: 14, fontWeight: '600', lineHeight: 18, minHeight: 36 },
  meta: { color: theme.text2, fontSize: 12 },
  scoreRow: { flexDirection: 'row', alignItems: 'center', gap: 7, marginTop: 4 },
  track: { flex: 1, height: 6, borderRadius: 3, backgroundColor: theme.bg2, overflow: 'hidden' },
  fill: { height: '100%', borderRadius: 3, backgroundColor: theme.blue },
  scoreText: { color: theme.text2, fontSize: 11 },
  chip: {
    alignSelf: 'flex-start', marginTop: 6, backgroundColor: theme.bg2, borderRadius: 980,
    paddingVertical: 4, paddingHorizontal: 9,
  },
  chipRated: { backgroundColor: theme.amberBg },
  chipText: { color: theme.text2, fontSize: 11.5 },
  chipTextRated: { color: theme.amber },
  action: {
    flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 4, marginTop: 8,
    borderWidth: 1, borderColor: theme.line, borderRadius: 980, paddingVertical: 6,
  },
  actionText: { color: theme.blue, fontSize: 12.5, fontWeight: '600' },
  actionTextRemove: { color: '#c0392b' },
  centre: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 30, gap: 12 },
  error: { color: theme.text2, fontSize: 13.5, textAlign: 'center', lineHeight: 19 },
  retry: {
    borderWidth: 1, borderColor: theme.line, borderRadius: 980, paddingVertical: 9,
    paddingHorizontal: 18,
  },
  retryText: { color: theme.text, fontWeight: '600', fontSize: 14 },
  empty: { color: theme.text2, textAlign: 'center', marginTop: 40 },
});
