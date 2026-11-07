import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:agentic_college_management/voice_recording.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('records microphone audio as WebM in Chrome', (tester) async {
    expect(kIsWeb, isTrue);

    final recording = VoiceRecording();
    try {
      await recording.start();
      await Future<void>.delayed(const Duration(milliseconds: 500));
      final result = await recording.stop();

      expect(result.filename, endsWith('.webm'));
      expect(result.bytes, isNotEmpty);
    } finally {
      await recording.dispose();
    }
  });
}
