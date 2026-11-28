import { router } from 'expo-router';

import { PasswordForm } from '../src/password-form';
import { Screen } from '../src/ui';

export default function ChangePassword() {
  return (
    <Screen>
      <PasswordForm onDone={() => router.back()} />
    </Screen>
  );
}
