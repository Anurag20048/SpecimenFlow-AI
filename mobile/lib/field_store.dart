import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:sqflite/sqflite.dart';
import 'package:uuid/uuid.dart';

class FieldStore {
  final Dio http;
  final FlutterSecureStorage secure;
  final Database database;
  String username = '';

  FieldStore(this.http, this.secure, this.database);

  static Future<FieldStore> open(String endpoint) async {
    final database = await openDatabase(
      '${await getDatabasesPath()}/specimenflow.sqlite',
      version: 1,
      onCreate: (db, _) => db.execute(
        'CREATE TABLE outbox (id TEXT PRIMARY KEY, owner TEXT NOT NULL, '
        'appointment TEXT NOT NULL, payload TEXT NOT NULL, sequence INTEGER NOT NULL)',
      ),
    );
    return FieldStore(
      Dio(BaseOptions(baseUrl: endpoint, connectTimeout: const Duration(seconds: 5),
          receiveTimeout: const Duration(seconds: 10))),
      const FlutterSecureStorage(),
      database,
    );
  }

  Future<Response<dynamic>> request(String path, {Map<String, dynamic>? data, String? key}) async {
    final session = await secure.read(key: 'sessionid');
    final csrf = await secure.read(key: 'csrftoken');
    final response = await http.request<dynamic>(path, data: data,
        options: Options(method: data == null ? 'GET' : 'POST', headers: {
          'Cookie': [if (session != null) 'sessionid=$session', if (csrf != null) 'csrftoken=$csrf'].join('; '),
          if (csrf != null) 'X-CSRFToken': csrf,
          if (key != null) 'Idempotency-Key': key,
        }));
    for (final value in response.headers['set-cookie'] ?? <String>[]) {
      final pair = value.split(';').first;
      final split = pair.indexOf('=');
      if (split <= 0) continue;
      final name = pair.substring(0, split);
      if (name == 'sessionid' || name == 'csrftoken') {
        await secure.write(key: name, value: pair.substring(split + 1));
      }
    }
    return response;
  }

  Future<void> openSession(String user, String password) async {
    await request('/csrf');
    await request('/login', data: {'username': user, 'password': password});
    final response = await request('/session');
    final session = response.data as Map<String, dynamic>;
    if (session['role'] != 'collector') {
      await request('/logout', data: {});
      throw StateError('Use a phlebotomist account in the field app.');
    }
    username = session['username'] as String;
  }

  Future<List<Map<String, dynamic>>> visits() async {
    final response = await request('/appointments');
    return (response.data as List).cast<Map<String, dynamic>>();
  }

  Future<List<Map<String, dynamic>>> devices() async {
    final response = await request('/directory');
    return (response.data['devices'] as List).cast<Map<String, dynamic>>();
  }

  Future<int> queued() async {
    if (username.isEmpty) return 0;
    final rows = await database.rawQuery('SELECT COUNT(*) AS count FROM outbox WHERE owner = ?', [username]);
    return Sqflite.firstIntValue(rows) ?? 0;
  }

  Future<void> enqueue(String appointment, Map<String, dynamic> payload) async {
    if (username.isEmpty) throw StateError('Sign in to queue a record.');
    await database.insert('outbox', {
      'id': const Uuid().v4(),
      'owner': username,
      'sequence': DateTime.now().microsecondsSinceEpoch,
      'appointment': appointment,
      'payload': jsonEncode(payload),
    });
  }

  Future<void> sync() async {
    final pending = await database.query('outbox', where: 'owner = ?', whereArgs: [username], orderBy: 'sequence');
    for (final item in pending) {
      await request('/appointments/${item['appointment']}',
          data: (jsonDecode(item['payload'] as String) as Map).cast<String, dynamic>(),
          key: item['id'] as String);
      await database.delete('outbox', where: 'id = ?', whereArgs: [item['id']]);
    }
  }
}
