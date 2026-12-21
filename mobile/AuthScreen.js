import { useState } from 'react';
import {
  ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text,
  TextInput, View,
} from 'react-native';

import { API, signIn, signUp } from './api';
import { theme } from './theme';

export default function AuthScreen({ onDone }) {
  const [registering, setRegistering] = useState(false);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    if (!username.trim() || !password) {
      setError('Enter a username and password.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = registering
        ? await signUp(username.trim(), password)
        : await signIn(username.trim(), password);
      setPassword('');
      onDone(result.username);
    } catch (caught) {
      setError(caught.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.page}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <ScrollView contentContainerStyle={styles.inner} keyboardShouldPersistTaps="handled">
        <Text style={styles.brand}>CineMatch</Text>
        <Text style={styles.tagline}>
          {registering
            ? 'Create an account to build a taste profile.'
            : 'Sign in to see films picked for you.'}
        </Text>

        <TextInput
          style={styles.field}
          value={username}
          onChangeText={setUsername}
          placeholder="Username"
          placeholderTextColor={theme.text3}
          autoCapitalize="none"
          autoCorrect={false}
          textContentType="username"
        />
        <TextInput
          style={styles.field}
          value={password}
          onChangeText={setPassword}
          placeholder="Password"
          placeholderTextColor={theme.text3}
          autoCapitalize="none"
          autoCorrect={false}
          secureTextEntry
          textContentType={registering ? 'newPassword' : 'password'}
          onSubmitEditing={submit}
          returnKeyType="go"
        />

        {registering ? (
          <Text style={styles.hint}>
            3–32 letters, numbers or underscores. At least 8 characters for the password.
          </Text>
        ) : null}

        {error ? <Text style={styles.error}>{error}</Text> : null}

        <Pressable style={[styles.button, busy && styles.buttonBusy]} onPress={submit} disabled={busy}>
          {busy ? (
            <ActivityIndicator color="#fff" />
          ) : (
            <Text style={styles.buttonText}>{registering ? 'Create account' : 'Sign in'}</Text>
          )}
        </Pressable>

        <Pressable
          onPress={() => { setRegistering(!registering); setError(null); }}
          hitSlop={10}
          style={styles.switch}
        >
          <Text style={styles.switchText}>
            {registering ? 'Already have an account? Sign in' : 'New here? Create an account'}
          </Text>
        </Pressable>

        <Text style={styles.host}>{API}</Text>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: theme.bg },
  inner: { flexGrow: 1, justifyContent: 'center', padding: 28 },
  brand: { fontSize: 30, fontWeight: '700', color: theme.text, letterSpacing: -0.7 },
  tagline: { color: theme.text2, fontSize: 14.5, marginTop: 6, marginBottom: 26, lineHeight: 20 },
  field: {
    backgroundColor: theme.bg2, borderRadius: 12, paddingHorizontal: 15, paddingVertical: 13,
    fontSize: 16, color: theme.text, marginBottom: 10,
  },
  hint: { color: theme.text3, fontSize: 12, lineHeight: 17, marginBottom: 4 },
  error: { color: '#c0392b', fontSize: 13.5, marginTop: 6, lineHeight: 19 },
  button: {
    backgroundColor: theme.blue, borderRadius: 980, paddingVertical: 14, alignItems: 'center',
    marginTop: 16, minHeight: 50, justifyContent: 'center',
  },
  buttonBusy: { opacity: 0.7 },
  buttonText: { color: '#fff', fontWeight: '600', fontSize: 16 },
  switch: { marginTop: 18, alignItems: 'center' },
  switchText: { color: theme.blue, fontSize: 14 },
  host: { color: theme.text3, fontSize: 11, textAlign: 'center', marginTop: 34 },
});
