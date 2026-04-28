/**
 * TriageChatScreen — Main UI for symptom triage conversation.
 *
 * This screen demonstrates:
 * - MVVM binding (ViewModel drives all state)
 * - Optimistic UI updates
 * - Accessibility compliance
 * - Performance optimization (FlatList, memoized components)
 */
import React, { useState, useCallback, useRef, memo } from 'react';
import {
  View,
  Text,
  TextInput,
  FlatList,
  TouchableOpacity,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
  ActivityIndicator,
  SafeAreaView,
  StatusBar,
} from 'react-native';
import { TriageMessage, URGENCY_CONFIG } from '../../domain/entities/TriageSession';
import { useTriageViewModel } from '../viewmodels/useTriageViewModel';

// ============================================================
// Message Bubble Component (Memoized for FlatList performance)
// ============================================================
const MessageBubble = memo(({ message }: { message: TriageMessage }) => {
  const isUser = message.role === 'user';

  return (
    <View
      style={[
        styles.messageBubble,
        isUser ? styles.userBubble : styles.assistantBubble,
      ]}
      accessibilityRole="text"
      accessibilityLabel={`${isUser ? 'You' : 'AI Assistant'}: ${message.content}`}
    >
      {!isUser && (
        <View style={styles.assistantHeader}>
          <Text style={styles.assistantLabel}>🤖 AI Health Assistant</Text>
          {message.confidenceScore !== undefined && (
            <ConfidenceBadge score={message.confidenceScore} />
          )}
        </View>
      )}

      <Text style={[styles.messageText, isUser && styles.userMessageText]}>
        {message.content}
      </Text>

      {/* Follow-up suggestions */}
      {message.followUpSuggestions && message.followUpSuggestions.length > 0 && (
        <View style={styles.suggestions}>
          {message.followUpSuggestions.map((suggestion, i) => (
            <TouchableOpacity
              key={i}
              style={styles.suggestionChip}
              accessibilityRole="button"
              accessibilityLabel={`Quick reply: ${suggestion}`}
            >
              <Text style={styles.suggestionText}>{suggestion}</Text>
            </TouchableOpacity>
          ))}
        </View>
      )}

      {/* Citations */}
      {message.citations && message.citations.length > 0 && (
        <View style={styles.citations}>
          <Text style={styles.citationsLabel}>Sources:</Text>
          {message.citations.map((cite, i) => (
            <Text key={i} style={styles.citationText}>
              📄 {cite.source} — {cite.title}
            </Text>
          ))}
        </View>
      )}
    </View>
  );
});

// ============================================================
// Confidence Badge
// ============================================================
const ConfidenceBadge = ({ score }: { score: number }) => {
  const getColor = () => {
    if (score >= 0.9) return '#16A34A';
    if (score >= 0.7) return '#D97706';
    if (score >= 0.5) return '#EA580C';
    return '#DC2626';
  };

  return (
    <View style={[styles.confidenceBadge, { backgroundColor: getColor() + '20' }]}>
      <Text style={[styles.confidenceText, { color: getColor() }]}>
        {Math.round(score * 100)}% confidence
      </Text>
    </View>
  );
};

// ============================================================
// Urgency Banner
// ============================================================
const UrgencyBanner = ({ level }: { level: string }) => {
  const config = URGENCY_CONFIG[level as keyof typeof URGENCY_CONFIG];
  if (!config) return null;

  return (
    <View style={[styles.urgencyBanner, { backgroundColor: config.bgColor }]}>
      <Text style={styles.urgencyIcon}>{config.icon}</Text>
      <View>
        <Text style={[styles.urgencyLabel, { color: config.color }]}>
          {config.label}
        </Text>
        <Text style={styles.urgencyAction}>{config.action}</Text>
      </View>
    </View>
  );
};

// ============================================================
// Main Screen
// ============================================================
export function TriageChatScreen({ repository }: { repository: any }) {
  const vm = useTriageViewModel(repository);
  const [inputText, setInputText] = useState('');
  const flatListRef = useRef<FlatList>(null);

  const handleSend = useCallback(() => {
    if (!inputText.trim()) return;
    const text = inputText;
    setInputText('');

    if (vm.phase === 'idle') {
      vm.startSession(text);
    } else {
      vm.sendMessage(text);
    }
  }, [inputText, vm]);

  const renderMessage = useCallback(
    ({ item }: { item: TriageMessage }) => <MessageBubble message={item} />,
    []
  );

  const keyExtractor = useCallback((item: TriageMessage) => item.id, []);

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="light-content" />

      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.headerTitle}>AI Symptom Assessment</Text>
        <Text style={styles.headerSubtitle}>
          {vm.phase === 'idle'
            ? 'Describe your symptoms to get started'
            : `Session: ${vm.messages.length} messages`}
        </Text>
      </View>

      {/* Emergency Banner */}
      {vm.isEmergency && <UrgencyBanner level="emergency" />}

      {/* Assessment Result */}
      {vm.assessment && <UrgencyBanner level={vm.assessment.urgencyLevel} />}

      {/* Chat Messages */}
      <FlatList
        ref={flatListRef}
        data={vm.messages}
        renderItem={renderMessage}
        keyExtractor={keyExtractor}
        contentContainerStyle={styles.messagesList}
        onContentSizeChange={() => flatListRef.current?.scrollToEnd()}
        // Performance optimizations
        removeClippedSubviews={true}
        maxToRenderPerBatch={10}
        windowSize={10}
        initialNumToRender={15}
        getItemLayout={undefined} // Dynamic height
      />

      {/* Loading indicator */}
      {(vm.isLoading || vm.isSending) && (
        <View style={styles.loadingContainer}>
          <ActivityIndicator size="small" color="#6366F1" />
          <Text style={styles.loadingText}>
            {vm.isLoading ? 'Analyzing...' : 'Processing...'}
          </Text>
        </View>
      )}

      {/* Error display */}
      {vm.error && (
        <View style={styles.errorContainer}>
          <Text style={styles.errorText}>⚠️ {vm.error}</Text>
        </View>
      )}

      {/* Assessment button */}
      {vm.phase === 'chatting' && vm.messages.length >= 4 && (
        <TouchableOpacity
          style={styles.assessmentButton}
          onPress={vm.requestAssessment}
          accessibilityRole="button"
          accessibilityLabel="Get triage assessment"
        >
          <Text style={styles.assessmentButtonText}>Get Assessment</Text>
        </TouchableOpacity>
      )}

      {/* Input area */}
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
        keyboardVerticalOffset={90}
      >
        <View style={styles.inputContainer}>
          <TextInput
            style={styles.textInput}
            value={inputText}
            onChangeText={setInputText}
            placeholder={
              vm.phase === 'idle'
                ? 'Describe your symptoms...'
                : 'Add more details...'
            }
            placeholderTextColor="#9CA3AF"
            multiline
            maxLength={2000}
            returnKeyType="send"
            onSubmitEditing={handleSend}
            accessibilityLabel="Symptom input"
            accessibilityHint="Type your symptoms and press send"
          />
          <TouchableOpacity
            style={[
              styles.sendButton,
              (!inputText.trim() || vm.isSending) && styles.sendButtonDisabled,
            ]}
            onPress={handleSend}
            disabled={!inputText.trim() || vm.isSending}
            accessibilityRole="button"
            accessibilityLabel="Send message"
          >
            <Text style={styles.sendButtonText}>→</Text>
          </TouchableOpacity>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

// ============================================================
// Styles
// ============================================================
const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0F172A',
  },
  header: {
    paddingHorizontal: 20,
    paddingVertical: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1E293B',
  },
  headerTitle: {
    fontSize: 20,
    fontWeight: '700',
    color: '#F8FAFC',
  },
  headerSubtitle: {
    fontSize: 13,
    color: '#94A3B8',
    marginTop: 2,
  },
  messagesList: {
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  messageBubble: {
    maxWidth: '85%',
    borderRadius: 16,
    padding: 14,
    marginBottom: 10,
  },
  userBubble: {
    alignSelf: 'flex-end',
    backgroundColor: '#6366F1',
    borderBottomRightRadius: 4,
  },
  assistantBubble: {
    alignSelf: 'flex-start',
    backgroundColor: '#1E293B',
    borderBottomLeftRadius: 4,
  },
  assistantHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  assistantLabel: {
    fontSize: 12,
    fontWeight: '600',
    color: '#94A3B8',
  },
  messageText: {
    fontSize: 15,
    lineHeight: 22,
    color: '#E2E8F0',
  },
  userMessageText: {
    color: '#FFFFFF',
  },
  confidenceBadge: {
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 10,
  },
  confidenceText: {
    fontSize: 11,
    fontWeight: '600',
  },
  suggestions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    marginTop: 10,
    gap: 6,
  },
  suggestionChip: {
    backgroundColor: '#334155',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 14,
  },
  suggestionText: {
    fontSize: 13,
    color: '#93C5FD',
  },
  citations: {
    marginTop: 10,
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: '#334155',
  },
  citationsLabel: {
    fontSize: 11,
    color: '#64748B',
    marginBottom: 4,
  },
  citationText: {
    fontSize: 12,
    color: '#94A3B8',
    marginBottom: 2,
  },
  urgencyBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 14,
    marginHorizontal: 16,
    marginTop: 8,
    borderRadius: 12,
    gap: 12,
  },
  urgencyIcon: {
    fontSize: 24,
  },
  urgencyLabel: {
    fontSize: 16,
    fontWeight: '700',
  },
  urgencyAction: {
    fontSize: 13,
    color: '#475569',
  },
  inputContainer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    padding: 12,
    borderTopWidth: 1,
    borderTopColor: '#1E293B',
    backgroundColor: '#0F172A',
  },
  textInput: {
    flex: 1,
    backgroundColor: '#1E293B',
    borderRadius: 20,
    paddingHorizontal: 16,
    paddingVertical: 10,
    fontSize: 15,
    color: '#F8FAFC',
    maxHeight: 100,
    marginRight: 8,
  },
  sendButton: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: '#6366F1',
    justifyContent: 'center',
    alignItems: 'center',
  },
  sendButtonDisabled: {
    opacity: 0.4,
  },
  sendButtonText: {
    fontSize: 20,
    color: '#FFFFFF',
    fontWeight: '700',
  },
  loadingContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingVertical: 8,
    gap: 8,
  },
  loadingText: {
    fontSize: 13,
    color: '#94A3B8',
  },
  errorContainer: {
    margin: 16,
    padding: 12,
    backgroundColor: '#FEE2E2',
    borderRadius: 8,
  },
  errorText: {
    fontSize: 14,
    color: '#DC2626',
  },
  assessmentButton: {
    margin: 16,
    padding: 14,
    backgroundColor: '#6366F1',
    borderRadius: 12,
    alignItems: 'center',
  },
  assessmentButtonText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#FFFFFF',
  },
});
