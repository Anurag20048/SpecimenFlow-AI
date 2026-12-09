import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import 'field_store.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  const endpoint = String.fromEnvironment('API_URL', defaultValue: 'http://10.0.2.2:8090/api');
  runApp(FieldApp(store: await FieldStore.open(endpoint)));
}

class FieldApp extends StatelessWidget {
  final FieldStore store;
  const FieldApp({required this.store, super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'SpecimenFlow AI',
    theme: ThemeData(colorSchemeSeed: const Color(0xff08766a), useMaterial3: true),
    home: FieldScreen(store: store),
  );
}

class FieldScreen extends StatefulWidget {
  final FieldStore store;
  const FieldScreen({required this.store, super.key});
  @override
  State<FieldScreen> createState() => _FieldScreenState();
}

class _FieldScreenState extends State<FieldScreen> {
  final user = TextEditingController(text: 'collector');
  final password = TextEditingController();
  final barcode = TextEditingController();
  List<Map<String, dynamic>> visits = [];
  List<Map<String, dynamic>> devices = [];
  bool busy = false;
  String notice = '';
  int queued = 0;

  @override
  void dispose() {
    user.dispose();
    password.dispose();
    barcode.dispose();
    super.dispose();
  }

  Future<void> refresh() async {
    visits = await widget.store.visits();
    devices = await widget.store.devices();
  }

  Future<void> work(Future<void> Function() task) async {
    setState(() { busy = true; notice = ''; });
    try {
      await task();
    } on DioException catch (error) {
      final body = error.response?.data;
      notice = body is Map
        ? (body['detail'] ?? body.values.join(' ')).toString()
        : 'Connection unavailable. Queued work can be synced when online.';
    } catch (error) {
      notice = error.toString();
    } finally {
      queued = await widget.store.queued();
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> scan() async {
    final value = await Navigator.of(context).push<String>(
      MaterialPageRoute(builder: (_) => const ScannerScreen()),
    );
    if (value != null && mounted) setState(() => barcode.text = value);
  }

  @override
  Widget build(BuildContext context) {
    final signedIn = widget.store.username.isNotEmpty;
    return Scaffold(appBar: AppBar(title: const Text('SpecimenFlow AI')),
      body: ListView(padding: const EdgeInsets.all(20), children: [
        if (notice.isNotEmpty) Text(notice, semanticsLabel: notice),
        if (busy) const LinearProgressIndicator(),
        if (!signedIn) ...[
          TextField(controller: user, decoration: const InputDecoration(labelText: 'Username')),
          TextField(controller: password, obscureText: true, decoration: const InputDecoration(labelText: 'Password')),
          FilledButton(onPressed: busy ? null : () => work(() async {
            await widget.store.openSession(user.text, password.text);
            password.clear();
            await refresh();
          }), child: const Text('Sign in')),
        ] else ...[
          Text('Assigned visits · $queued queued'),
          Wrap(spacing: 12, children: [
            FilledButton(onPressed: busy ? null : () => work(() async {
              await widget.store.sync();
              await refresh();
            }), child: const Text('Sync queued work')),
            OutlinedButton(onPressed: busy ? null : () => work(refresh), child: const Text('Refresh')),
          ]),
          TextField(controller: barcode, decoration: const InputDecoration(labelText: 'Synthetic barcode')),
          OutlinedButton(onPressed: busy ? null : scan, child: const Text('Scan barcode')),
          for (final visit in visits) Card(child: ListTile(
            title: Text(visit['service'].toString()),
            subtitle: Text('${visit['start']} · ${visit['stage'] ?? visit['state']}'),
            trailing: visit['state'] == 'assigned' && visit['consent'] == true
              ? TextButton(onPressed: busy ? null : () async {
                final verified = await showDialog<bool>(context: context, builder: (context) => AlertDialog(
                  title: const Text('Confirm synthetic identity'),
                  content: const Text('Record collection for this assigned visit?'),
                  actions: [
                    TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
                    TextButton(onPressed: () => Navigator.pop(context, true), child: const Text('Confirm')),
                  ],
                ));
                if (verified != true || !mounted) return;
                await work(() => widget.store.enqueue(visit['id'] as String, {
                  'action': 'collect', 'verified': true,
                  if (barcode.text.trim().isNotEmpty) 'barcode': barcode.text.trim(),
                }));
              }, child: const Text('Queue collection'))
              : visit['stage'] == 'collected' ? PopupMenuButton<int>(
                tooltip: 'Queue custody handover',
                onSelected: (device) => work(() => widget.store.enqueue(visit['id'] as String, {
                  'action': 'handover', 'device': device,
                })),
                itemBuilder: (_) => devices.map((device) => PopupMenuItem<int>(
                  value: device['id'] as int, child: Text(device['name'] as String),
                )).toList(),
              ) : null,
          )),
        ],
      ]),
    );
  }
}

class ScannerScreen extends StatefulWidget {
  const ScannerScreen({super.key});
  @override
  State<ScannerScreen> createState() => _ScannerState();
}
class _ScannerState extends State<ScannerScreen> {
  bool selected = false;
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Scan synthetic barcode')),
    body: MobileScanner(onDetect: (capture) {
      final match = capture.barcodes.where((item) => RegExp(r'^SF-[A-Z0-9]{6,28}$').hasMatch(item.rawValue ?? ''));
      if (!selected && match.isNotEmpty) {
        selected = true;
        Navigator.pop(context, match.first.rawValue);
      }
    }),
  );
}
