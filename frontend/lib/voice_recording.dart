import 'package:cross_file/cross_file.dart';
import 'package:flutter/foundation.dart';
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

class RecordedVoice {
  final Uint8List bytes;
  final String filename;

  const RecordedVoice({required this.bytes, required this.filename});
}

class VoiceRecordingException implements Exception {
  final String message;

  const VoiceRecordingException(this.message);

  @override
  String toString() => message;
}

class VoiceRecording {
  final AudioRecorder _recorder;
  String? _recordingPath;
  String? _recordingFilename;

  VoiceRecording({AudioRecorder? recorder})
    : _recorder = recorder ?? AudioRecorder();

  Future<void> start() async {
    const encoder = kIsWeb ? AudioEncoder.opus : AudioEncoder.aacLc;

    try {
      if (!await _recorder.isEncoderSupported(encoder)) {
        throw const VoiceRecordingException(
          kIsWeb
              ? 'Audio recording is not supported by this browser. Try a current version of Chrome.'
              : 'Audio recording is not supported on this device.',
        );
      }

      if (!await _recorder.hasPermission()) {
        throw const VoiceRecordingException(
          'Microphone access was denied or no microphone was found. Allow microphone access in browser or device settings and try again.',
        );
      }

      final timestamp = DateTime.now().millisecondsSinceEpoch;
      const extension = kIsWeb ? 'webm' : 'm4a';
      final filename = 'voice_$timestamp.$extension';
      final path = kIsWeb
          ? filename
          : '${(await getTemporaryDirectory()).path}/$filename';

      await _recorder.start(
        const RecordConfig(encoder: encoder, numChannels: 1),
        path: path,
      );
      if (!await _recorder.isRecording()) {
        throw const VoiceRecordingException(
          kIsWeb
              ? 'The browser did not start microphone recording. Check microphone permissions and try again.'
              : 'The device did not start microphone recording. Check app permissions and try again.',
        );
      }
      _recordingPath = path;
      _recordingFilename = filename;
    } on VoiceRecordingException {
      rethrow;
    } catch (error) {
      throw VoiceRecordingException(_friendlyError(error, web: kIsWeb));
    }
  }

  Future<RecordedVoice> stop() async {
    try {
      final path = await _recorder.stop() ?? _recordingPath;
      final filename = _recordingFilename;
      if (path == null || filename == null) {
        throw const VoiceRecordingException('The recording could not be saved.');
      }

      final bytes = await XFile(path).readAsBytes();
      if (bytes.isEmpty) {
        throw const VoiceRecordingException(
          'The recording is empty. Check microphone access and try again.',
        );
      }

      _recordingPath = null;
      _recordingFilename = null;
      return RecordedVoice(bytes: bytes, filename: filename);
    } on VoiceRecordingException {
      rethrow;
    } catch (error) {
      throw VoiceRecordingException(_friendlyError(error, web: kIsWeb));
    }
  }

  Future<void> dispose() => _recorder.dispose();

  static String _friendlyError(Object error, {required bool web}) {
    final detail = error.toString().toLowerCase();
    if (detail.contains('notallowederror') ||
        detail.contains('permission denied') ||
        detail.contains('permissiondismissed')) {
      return 'Microphone access was denied. Allow microphone access in browser or device settings and try again.';
    }
    if (detail.contains('notfounderror') ||
        detail.contains('no microphone') ||
        detail.contains('device not found')) {
      return 'No microphone was found. Connect a microphone and try again.';
    }
    if (web &&
        (detail.contains('securityerror') ||
            detail.contains('secure context') ||
            detail.contains('getusermedia'))) {
      return 'Microphone recording requires a supported browser on localhost or a secure HTTPS connection.';
    }
    if (web) {
      return 'This browser could not start microphone recording. Try a current version of Chrome and check microphone permissions.';
    }
    return 'Could not access the microphone. Check app permissions and try again.';
  }
}
