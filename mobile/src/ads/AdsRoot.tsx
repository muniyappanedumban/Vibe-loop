// The Ads Manager app (APP_VARIANT=ads): the same account and session as VibeLoop, its own three tabs.
import React, { useEffect, useState } from 'react';
import { NavigationContainer, DefaultTheme } from '@react-navigation/native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { loadToken, useSession } from '../lib/api';
import SignIn from '../screens/SignIn';
import { BillingScreen, CampaignsScreen, DashboardScreen } from './screens';
import { MoreScreen } from './readScreens';

const Tab = createBottomTabNavigator();
const NO_NAV = { navigate() {}, reset() {}, goBack() {}, setParams() {} } as any;

export default function AdsRoot() {
  const token = useSession(s => s.token);
  const [ready, setReady] = useState(false);
  useEffect(() => { loadToken().finally(() => setReady(true)); }, []);
  if (!ready) return null;
  if (!token) return <SafeAreaProvider><SignIn navigation={NO_NAV} route={{ params: {} }} /></SafeAreaProvider>;
  return (
    <SafeAreaProvider>
      <NavigationContainer theme={DefaultTheme}>
        <Tab.Navigator screenOptions={{ headerShown: false }}>
          <Tab.Screen name="Dashboard" component={DashboardScreen} />
          <Tab.Screen name="Campaigns" component={CampaignsScreen} />
          <Tab.Screen name="Billing" component={BillingScreen} />
          <Tab.Screen name="More" component={MoreScreen} />
        </Tab.Navigator>
      </NavigationContainer>
    </SafeAreaProvider>
  );
}
