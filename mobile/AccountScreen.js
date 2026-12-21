import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect } from '@react-navigation/native';
import { useCallback, useState } from 'react';
import { Alert, Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { API, getProfile } from './api';
import { useAuth } from './auth-context';
import { theme } from './theme';

function Stat({ icon, value, label }) {
  return (
    <View style={styles.stat}>
      <Ionicons name={icon} size={18} color={theme.blue} />
      <Text style={styles.statValue}>{value}</Text>
      <Text style={styles.statLabel}>{label}</Text>
    </View>
  );
}

export default function AccountScreen() {
  const { username, signOut, onAuthError } = useAuth();
  const [profile, setProfile] = useState(null);

  useFocusEffect(useCallback(() => {
    getProfile().then(setProfile).catch(onAuthError);
  }, [onAuthError]));

  const confirmSignOut = () => {
    Alert.alert('Sign out', `Sign out of ${username}?`, [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Sign out', style: 'destructive', onPress: signOut },
    ]);
  };

  return (
    <ScrollView style={styles.page} contentContainerStyle={styles.inner}>
      <View style={styles.identity}>
        <View style={styles.avatar}>
          <Text style={styles.avatarText}>
            {(username || '?').slice(0, 1).toUpperCase()}
          </Text>
        </View>
        <View style={styles.identityText}>
          <Text style={styles.username}>{username}</Text>
          <Text style={styles.signedIn}>Signed in</Text>
        </View>
      </View>

      {profile ? (
        <>
          <View style={styles.stats}>
            <Stat icon="eye-outline" value={profile.watched} label="watched" />
            <Stat icon="bookmark-outline" value={profile.watchlist} label="watchlist" />
            <Stat icon="sparkles-outline" value={profile.matched} label="in catalogue" />
          </View>

          <Text style={styles.section}>Your taste</Text>
          <Text style={styles.note}>
            Built from the {profile.liked} films you rated 4★ or more.
          </Text>
          {[['Genres', profile.genres], ['Directors', profile.directors], ['Actors', profile.actors]]
            .map(([label, values]) => (
              <View key={label} style={styles.row}>
                <Text style={styles.rowLabel}>{label}</Text>
                <View style={styles.pills}>
                  {values.length ? values.slice(0, 4).map((value) => (
                    <View key={value} style={styles.pill}>
                      <Text style={styles.pillText}>{value}</Text>
                    </View>
                  )) : <Text style={styles.pillEmpty}>Nothing yet</Text>}
                </View>
              </View>
            ))}
        </>
      ) : null}

      <Pressable style={styles.signOut} onPress={confirmSignOut}>
        <Ionicons name="log-out-outline" size={18} color="#c0392b" />
        <Text style={styles.signOutText}>Sign out</Text>
      </Pressable>

      <Text style={styles.host}>{API}</Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: theme.bg },
  inner: { padding: 18, paddingBottom: 40 },
  identity: { flexDirection: 'row', alignItems: 'center', gap: 14 },
  avatar: {
    width: 56, height: 56, borderRadius: 980, backgroundColor: theme.blue,
    alignItems: 'center', justifyContent: 'center',
  },
  avatarText: { color: '#fff', fontSize: 23, fontWeight: '700' },
  identityText: { flex: 1 },
  username: { color: theme.text, fontSize: 21, fontWeight: '700', letterSpacing: -0.3 },
  signedIn: { color: theme.text2, fontSize: 13, marginTop: 2 },
  stats: { flexDirection: 'row', gap: 10, marginTop: 22 },
  stat: {
    flex: 1, borderWidth: 1, borderColor: theme.line, borderRadius: theme.radius,
    paddingVertical: 14, alignItems: 'center', gap: 3,
  },
  statValue: { color: theme.text, fontSize: 19, fontWeight: '700' },
  statLabel: { color: theme.text2, fontSize: 11.5 },
  section: { fontSize: 17, fontWeight: '700', color: theme.text, marginTop: 28 },
  note: { color: theme.text2, fontSize: 12.5, marginTop: 4, marginBottom: 12, lineHeight: 18 },
  row: { marginBottom: 14 },
  rowLabel: { color: theme.text2, fontSize: 12, marginBottom: 7 },
  pills: { flexDirection: 'row', flexWrap: 'wrap', gap: 7 },
  pill: { backgroundColor: theme.bg2, borderRadius: 980, paddingVertical: 6, paddingHorizontal: 11 },
  pillText: { color: theme.text, fontSize: 12.5 },
  pillEmpty: { color: theme.text3, fontSize: 12.5 },
  signOut: {
    flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 7, marginTop: 26,
    borderWidth: 1, borderColor: theme.line, borderRadius: 980, paddingVertical: 13,
  },
  signOutText: { color: '#c0392b', fontWeight: '600', fontSize: 15 },
  host: { color: theme.text3, fontSize: 11, textAlign: 'center', marginTop: 24 },
});
