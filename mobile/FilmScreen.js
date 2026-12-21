import { useEffect, useState } from 'react';
import {
  ActivityIndicator, Image, Pressable, ScrollView, StyleSheet, Text, View,
} from 'react-native';

import { editLibrary, getFilm } from './api';
import { useAuth } from './auth-context';
import { theme } from './theme';

const STARS = [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5];

export default function FilmScreen({ route, navigation }) {
  const { title, year } = route.params;
  const { onAuthError } = useAuth();
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = () => {
    setError(null);
    getFilm(title, year)
      .then((data) => {
        setDetail(data);
        navigation.setOptions({ title: data.title });
      })
      .catch((caught) => { if (!onAuthError(caught)) setError(caught.message); });
  };
  useEffect(load, [title, year]);

  const act = async (action, rating) => {
    setBusy(true);
    try {
      await editLibrary(title, year, action, rating);
      setDetail(null);
      load();
    } catch (caught) {
      if (!onAuthError(caught)) setError(caught.message);
    } finally {
      setBusy(false);
    }
  };

  if (error) {
    return (
      <View style={styles.centre}>
        <Text style={styles.error}>{error}</Text>
        <Pressable onPress={() => navigation.goBack()}>
          <Text style={styles.back}>← Back</Text>
        </Pressable>
      </View>
    );
  }
  if (!detail) {
    return <View style={styles.centre}><ActivityIndicator color={theme.blue} /></View>;
  }

  const entry = detail.entry;
  const watched = entry && entry.watched;
  const why = detail.why;
  const peak = why && why.features.length ? why.features[0].value : 1;
  const top = why && why.pulledToward.length ? why.pulledToward[0].contribution : 1;

  return (
    <ScrollView style={styles.page} contentContainerStyle={styles.pageInner}>
      <View style={styles.head}>
        {detail.poster ? (
          <Image source={{ uri: detail.poster }} style={styles.poster} />
        ) : (
          <View style={[styles.poster, styles.posterEmpty]} />
        )}
        <View style={styles.headText}>
          <Text style={styles.title}>{detail.title}</Text>
          <Text style={styles.meta}>
            {[detail.year, detail.genres.split('|').slice(0, 2).join(', '),
              detail.tmdbRating ? `${detail.tmdbRating}/10 TMDB` : null]
              .filter(Boolean).join(' · ')}
          </Text>
          {detail.match !== null ? (
            <View style={styles.scoreRow}>
              <Text style={styles.score}>{Math.round(detail.match)}%</Text>
              <Text style={styles.scoreLabel}>match with{'\n'}your taste</Text>
            </View>
          ) : (
            <Text style={styles.scoreLabel}>Not scored — add it below.</Text>
          )}
        </View>
      </View>

      {detail.overview ? <Text style={styles.overview}>{detail.overview}</Text> : null}
      {detail.director ? (
        <Text style={styles.credits}>Directed by {detail.director.replace(/\|/g, ', ')}</Text>
      ) : null}

      <View style={styles.card}>
        {busy ? <ActivityIndicator color={theme.blue} /> : null}
        {watched ? (
          <>
            <Text style={styles.cardLabel}>
              Your rating{entry.rating ? `: ${entry.rating}/5` : ''}
            </Text>
            <View style={styles.stars}>
              {STARS.map((value) => (
                <Pressable
                  key={value}
                  onPress={() => act('rate', value)}
                  style={[styles.star, entry.rating === value && styles.starOn]}
                >
                  <Text style={[styles.starText, entry.rating === value && styles.starTextOn]}>
                    {value}
                  </Text>
                </Pressable>
              ))}
            </View>
            <Pressable style={styles.buttonGhost} onPress={() => act('remove')}>
              <Text style={styles.buttonGhostText}>Remove from library</Text>
            </Pressable>
          </>
        ) : entry && entry.watchlist ? (
          <>
            <Text style={styles.cardLabel}>On your watchlist</Text>
            <Pressable style={styles.button} onPress={() => act('watched')}>
              <Text style={styles.buttonText}>Mark as watched</Text>
            </Pressable>
            <Pressable style={styles.buttonGhost} onPress={() => act('remove')}>
              <Text style={styles.buttonGhostText}>Remove from watchlist</Text>
            </Pressable>
          </>
        ) : (
          <>
            <Text style={styles.cardLabel}>Not in your library yet</Text>
            <Pressable style={styles.button} onPress={() => act('watchlist')}>
              <Text style={styles.buttonText}>Add to watchlist</Text>
            </Pressable>
            <Pressable style={styles.buttonGhost} onPress={() => act('watched')}>
              <Text style={styles.buttonGhostText}>Mark as watched</Text>
            </Pressable>
          </>
        )}
      </View>

      {why && why.pulledToward.length ? (
        <>
          <Text style={styles.section}>Why you got this</Text>
          <Text style={styles.note}>
            The score is a similarity to a weighted average of everything you rated. These films
            contributed most of it — your rating sets the weight.
          </Text>
          {why.pulledToward.map((item) => (
            <View key={`${item.title}-${item.year}`} style={styles.row}>
              <View style={styles.rowHead}>
                <Text style={styles.rowTitle} numberOfLines={1}>{item.title}</Text>
                <Text style={styles.rowValue}>{item.rating}/5</Text>
              </View>
              <View style={styles.track}>
                <View style={[styles.fill, { width: `${Math.max(3, (item.contribution / top) * 100)}%` }]} />
              </View>
            </View>
          ))}

          {why.features.length ? (
            <>
              <Text style={styles.section}>The words behind the match</Text>
              <Text style={styles.note}>
                Cosine similarity is a sum over TF-IDF features: these are the terms that produced
                the score.
              </Text>
              {why.features.map((item) => (
                <View key={item.term} style={styles.row}>
                  <View style={styles.rowHead}>
                    <Text style={styles.rowTitle}>{item.term}</Text>
                  </View>
                  <View style={styles.track}>
                    <View style={[styles.fillSoft, { width: `${(item.value / peak) * 100}%` }]} />
                  </View>
                </View>
              ))}
            </>
          ) : null}

          {why.sharedGenres.concat(why.sharedPeople).length ? (
            <>
              <Text style={styles.section}>Shared with those films</Text>
              <View style={styles.pills}>
                {why.sharedGenres.slice(0, 3).concat(why.sharedPeople.slice(0, 3)).map((value) => (
                  <View key={value} style={styles.pill}><Text style={styles.pillText}>{value}</Text></View>
                ))}
              </View>
            </>
          ) : null}
        </>
      ) : null}
      <View style={{ height: 40 }} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: theme.bg },
  pageInner: { padding: 18 },
  centre: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: theme.bg, gap: 14 },
  back: { color: theme.text2, fontSize: 15, marginBottom: 14 },
  error: { color: '#c0392b', paddingHorizontal: 30, textAlign: 'center' },
  head: { flexDirection: 'row', gap: 14 },
  poster: { width: 120, height: 180, borderRadius: 10, backgroundColor: theme.bg2 },
  posterEmpty: { borderWidth: 1, borderColor: theme.line },
  headText: { flex: 1 },
  title: { fontSize: 22, fontWeight: '700', color: theme.text, letterSpacing: -0.4 },
  meta: { color: theme.text2, fontSize: 13, marginTop: 4 },
  scoreRow: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 12 },
  score: { fontSize: 34, fontWeight: '700', color: theme.blue, letterSpacing: -1 },
  scoreLabel: { color: theme.text2, fontSize: 12, marginTop: 10, lineHeight: 16 },
  overview: { color: theme.text, fontSize: 14, lineHeight: 21, marginTop: 16 },
  credits: { color: theme.text2, fontSize: 12, lineHeight: 18, marginTop: 8 },
  card: { borderWidth: 1, borderColor: theme.line, borderRadius: theme.radius, padding: 14, marginTop: 18, gap: 10 },
  cardLabel: { color: theme.text2, fontSize: 13 },
  stars: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  star: { paddingVertical: 7, paddingHorizontal: 10, borderRadius: 980, backgroundColor: theme.bg2 },
  starOn: { backgroundColor: theme.blue },
  starText: { color: theme.text, fontSize: 13, fontWeight: '600' },
  starTextOn: { color: '#fff' },
  button: { backgroundColor: theme.blue, borderRadius: 980, paddingVertical: 12, alignItems: 'center' },
  buttonText: { color: '#fff', fontWeight: '600', fontSize: 15 },
  buttonGhost: { borderWidth: 1, borderColor: theme.line, borderRadius: 980, paddingVertical: 12, alignItems: 'center' },
  buttonGhostText: { color: theme.text, fontWeight: '600', fontSize: 15 },
  section: { fontSize: 17, fontWeight: '700', color: theme.text, marginTop: 26, marginBottom: 6 },
  note: { color: theme.text2, fontSize: 12.5, lineHeight: 18, marginBottom: 12 },
  row: { marginBottom: 12 },
  rowHead: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 5 },
  rowTitle: { color: theme.text, fontSize: 13.5, flex: 1 },
  rowValue: { color: theme.text2, fontSize: 12.5 },
  track: { height: 8, borderRadius: 4, backgroundColor: theme.bg2, overflow: 'hidden' },
  fill: { height: '100%', borderRadius: 4, backgroundColor: theme.blue },
  fillSoft: { height: '100%', borderRadius: 4, backgroundColor: '#9ec8f5' },
  pills: { flexDirection: 'row', flexWrap: 'wrap', gap: 7 },
  pill: { backgroundColor: theme.bg2, borderRadius: 980, paddingVertical: 6, paddingHorizontal: 11 },
  pillText: { color: theme.text2, fontSize: 12.5 },
});
