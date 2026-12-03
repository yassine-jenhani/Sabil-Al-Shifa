import 'package:flutter/material.dart';
import 'screens/mesure.dart';

void main() => runApp(const DaftariApp());

class DaftariApp extends StatelessWidget {
  const DaftariApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Daftari',
      theme: ThemeData(colorSchemeSeed: Colors.teal, useMaterial3: true),
      home: const MesureScreen(),
    );
  }
}
