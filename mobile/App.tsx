import React, {useEffect} from 'react';
import {NavigationContainer} from '@react-navigation/native';
import {createNativeStackNavigator} from '@react-navigation/native-stack';
import {StatusBar, useColorScheme} from 'react-native';
import {SafeAreaProvider} from 'react-native-safe-area-context';

// Import our Triage Chat Screen
import {TriageChatScreen} from './src/features/triage/presentation/screens/TriageChatScreen';
// Import our DI Container and initialization
import {initializeDI, container, ServiceKeys} from './src/app/di/container';

const Stack = createNativeStackNavigator();

function App(): React.JSX.Element {
  const isDarkMode = useColorScheme() === 'dark';

  useEffect(() => {
    // Initialize Dependency Injection
    initializeDI();
  }, []);

  // Get the Triage Repository from DI
  // In a real app, we'd probably use a Context Provider for the repository
  const triageRepository = container.resolve(ServiceKeys.TriageRepository);

  return (
    <SafeAreaProvider>
      <NavigationContainer>
        <StatusBar barStyle={isDarkMode ? 'light-content' : 'dark-content'} />
        <Stack.Navigator
          screenOptions={{
            headerShown: false,
          }}>
          <Stack.Screen name="Triage">
            {props => (
              <TriageChatScreen {...props} repository={triageRepository} />
            )}
          </Stack.Screen>
        </Stack.Navigator>
      </NavigationContainer>
    </SafeAreaProvider>
  );
}

export default App;
