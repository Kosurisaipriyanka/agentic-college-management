import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:agentic_college_management/api_service.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const storageChannel = MethodChannel(
    'plugins.it_nomads.com/flutter_secure_storage',
  );

  void mockStoredToken() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(storageChannel, (call) async {
      if (call.method == 'read') return 'test-access-token';
      return null;
    });
    addTearDown(
      () => TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(storageChannel, null),
    );
  }

  test('voice recording bytes upload with parent recipient and WebM filename',
      () async {
    final uploadedBytes = Uint8List.fromList([0, 1, 2, 255, 10]);
    http.Request? capturedRequest;
    late Uint8List requestBody;
    mockStoredToken();

    await http.runWithClient(
      () async {
        await ApiService.instance.uploadVoice(
          'PAR2300100008',
          uploadedBytes,
          filename: 'voice_123.webm',
        );
      },
      () => MockClient((http.Request request) async {
        capturedRequest = request;
        requestBody = request.bodyBytes;
        return http.Response(
          jsonEncode({'message': 'Voice message uploaded successfully'}),
          200,
        );
      }),
    );

    final request = capturedRequest!;
    expect(request.url.path, '/voice-messages/upload');
    expect(
      request.headers['content-type'],
      startsWith('multipart/form-data; boundary='),
    );
    final requestText = String.fromCharCodes(requestBody);
    expect(requestText, contains('receiver_user_id'));
    expect(requestText, contains('PAR2300100008'));
    expect(requestText, contains('name="audio_file"'));
    expect(requestText, contains('filename="voice_123.webm"'));
    expect(requestText, contains(String.fromCharCodes(uploadedBytes)));
  });

  test('voice playback fetch preserves authenticated audio MIME and bytes',
      () async {
    final audioBytes = Uint8List.fromList([0, 1, 2, 255, 10]);
    http.Request? capturedRequest;
    mockStoredToken();

    final audio = await http.runWithClient(
      () => ApiService.instance.getAudio('/voice-messages/42/audio'),
      () => MockClient((request) async {
        capturedRequest = request;
        return http.Response.bytes(
          audioBytes,
          200,
          headers: {
            'content-type': 'audio/mp4',
            'content-disposition': 'attachment; filename="voice_42.m4a"',
          },
        );
      }),
    );

    expect(capturedRequest!.url.path, '/voice-messages/42/audio');
    expect(
      capturedRequest!.headers['authorization'],
      'Bearer test-access-token',
    );
    expect(audio.bytes, audioBytes);
    expect(audio.mimeType, 'audio/mp4');
    expect(audio.dataUri.data?.mimeType, 'audio/mp4');
    expect(audio.dataUri.data?.contentAsBytes(), audioBytes);
  });

  test('voice playback derives WebM MIME from attachment filename', () async {
    mockStoredToken();

    final audio = await http.runWithClient(
      () => ApiService.instance.getAudio('/voice-messages/43/audio'),
      () => MockClient((_) async => http.Response.bytes(
            [1, 2, 3],
            200,
            headers: {
              'content-type': 'application/octet-stream',
              'content-disposition': 'attachment; filename="voice_43.webm"',
            },
          )),
    );

    expect(audio.mimeType, 'audio/webm');
    expect(audio.dataUri.data?.mimeType, 'audio/webm');
  });

  test('voice playback normalizes WebM audio MIME returned as video/webm',
      () async {
    mockStoredToken();

    final audio = await http.runWithClient(
      () => ApiService.instance.getAudio('/voice-messages/45/audio'),
      () => MockClient((_) async => http.Response.bytes(
            [1, 2, 3],
            200,
            headers: {'content-type': 'video/webm'},
          )),
    );

    expect(audio.mimeType, 'audio/webm');
  });

  test('voice playback rejects a successful non-audio response', () async {
    mockStoredToken();

    await expectLater(
      http.runWithClient(
        () => ApiService.instance.getAudio('/voice-messages/44/audio'),
        () => MockClient((_) async => http.Response(
              '{"detail":"not an audio stream"}',
              200,
              headers: {'content-type': 'application/json'},
            )),
      ),
      throwsA(isA<Exception>()),
    );
  });

  test('attendance and roster uploads send bytes and filenames', () async {
    final uploadedBytes = Uint8List.fromList([0, 1, 2, 255, 10]);
    final requests = <http.Request>[];
    final bodies = <Uint8List>[];
    mockStoredToken();

    await http.runWithClient(
      () async {
        await ApiService.instance
            .uploadAttendance('attendance.xlsx', uploadedBytes);
        await ApiService.instance.uploadRoster(
          '/hod/import-students',
          'students.csv',
          uploadedBytes,
        );
      },
      () => MockClient((http.Request request) async {
        requests.add(request);
        bodies.add(request.bodyBytes);
        return http.Response(jsonEncode({'message': 'ok'}), 200);
      }),
    );

    expect(requests.map((request) => request.url.path), [
      '/attendance/upload',
      '/hod/import-students',
    ]);

    final attendanceBody = String.fromCharCodes(bodies[0]);
    expect(attendanceBody, contains('filename="attendance.xlsx"'));
    expect(attendanceBody, contains(String.fromCharCodes(uploadedBytes)));

    final rosterBody = String.fromCharCodes(bodies[1]);
    expect(rosterBody, contains('filename="students.csv"'));
    expect(rosterBody, contains(String.fromCharCodes(uploadedBytes)));
  });
}
