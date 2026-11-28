import { Text } from 'react-native';

import { useAuth } from '../src/auth';
import { useI18n } from '../src/i18n';
import { PasswordForm } from '../src/password-form';
import { Button, Card, colors, H, Screen } from '../src/ui';

/** Shown instead of the app until someone given a password by the platform admin picks their own. */
export default function FirstPassword() {
  const { t } = useI18n();
  const { user, logout } = useAuth();
  return (
    <Screen>
      <Card style={{ backgroundColor: colors.primarySoft }}>
        <H>{t.firstPasswordTitle}</H>
        <Text style={{ color: colors.text }}>{t.firstPasswordText}</Text>
        <Text style={{ color: colors.muted, marginTop: 6 }}>{user?.business.name} · {user?.phone}</Text>
      </Card>
      <PasswordForm />
      <Button variant="outline" title={t.logout} onPress={logout} />
    </Screen>
  );
}
