import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';

const api = 'http://127.0.0.1:8000'; // avec "adb reverse tcp:8000 tcp:8000"
const uniteProfil = 'g/L';           // à lire depuis le profil, plus tard
const patientId = 1;                 // patient de démo créé par seed.py

const moments = {
  'a_jeun': 'À jeun',
  'avant_repas': 'Avant repas',
  'apres_repas': 'Après repas (≈ 2 h)',   // glycémie après repas : environ 90 à 120 minutes après le repas
  'coucher': 'Coucher',
};

const contextes = {
  'repas_copieux': 'Repas copieux',
  'repas_saute': 'Repas sauté',
  'activite': 'Effort',
  'malade': 'Malade',
  'stress': 'Stress',
  'oubli': 'Médicament oublié',
  'tremblements_sueurs': 'Tremblements / sueurs',
  'question_medecin': 'Question pour le médecin',
};

/// Boutons « Plus… » (facteurs d'hypoglycémie courants).
const contextesPlus = {
  'alcool': 'Alcool',
  'doute_dose': 'Doute sur ma dose',
  'jeune': 'Jeûne',
};

/// Affiche 126.0 comme "126" et 1.32 comme "1.32".
String _fmt(dynamic v) =>
    v is num ? (v == v.roundToDouble() ? v.toInt().toString() : v.toString()) : '';

class MesureScreen extends StatefulWidget {
  const MesureScreen({super.key});

  @override
  State<MesureScreen> createState() => _MesureScreenState();
}

class _MesureScreenState extends State<MesureScreen> {
  XFile? _photo;                         // la photo prise
  Map<String, dynamic>? _lecture;        // ce que l'IA a lu
  final _valeurCtrl = TextEditingController();
  bool _valeurOk = false;                // le patient a validé la valeur
  bool _modifier = false;                // le patient corrige la valeur
  String? _moment;
  final Set<String> _contexte = {};
  bool _enCours = false;
  bool _plus = false;                    // afficher les boutons « Plus… »

  /// Valeur en mg/dL (pour savoir si elle est basse). 1 g/L = 100 mg/dL ; 1 mmol/L = 18 mg/dL.
  double? get _mg {
    final v = double.tryParse(_valeurCtrl.text.replaceAll(',', '.'));
    if (v == null) return null;
    final u = (_lecture?['unite'] ?? uniteProfil) as String;
    return u == 'g/L' ? v * 100 : (u == 'mmol/L' ? v * 18 : v);
  }

  Future<void> _prendrePhoto() async {
    final photo = await ImagePicker().pickImage(
        source: ImageSource.camera, maxWidth: 1024, imageQuality: 85);
    if (photo == null) return;           // le patient a annulé
    setState(() {
      _photo = photo;
      _lecture = null;
      _valeurOk = false;
      _modifier = false;
      _enCours = true;
    });
    try {
      final req = http.MultipartRequest('POST', Uri.parse('$api/lire-photo'))
        ..fields['unite_profil'] = uniteProfil
        ..files.add(await http.MultipartFile.fromPath('photo', photo.path));
      final rep = await http.Response.fromStream(await req.send());
      final lecture = jsonDecode(utf8.decode(rep.bodyBytes)) as Map<String, dynamic>;
      if (!mounted) return;
      final alertesLecteur = ((lecture['alertes'] as List?) ?? []).cast<String>();
      if (alertesLecteur.isNotEmpty) {
        // LO ou HI : texte FIXE affiché tout de suite, avant toute autre étape.
        await showDialog<void>(
          context: context,
          builder: (_) => AlertDialog(
            content: Text(alertesLecteur.join('\n\n'), style: const TextStyle(fontSize: 20)),
            actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('OK'))],
          ),
        );
      }
      if (!mounted) return;
      setState(() {
        _lecture = lecture;
        _valeurCtrl.text = _fmt(lecture['valeur']);
        if (lecture['lisible'] != true) {
          _modifier = true;              // illisible : on passe directement au clavier
          _valeurOk = true;
        }
      });
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Serveur injoignable : $e')));
    } finally {
      if (mounted) setState(() => _enCours = false);
    }
  }

  Future<void> _enregistrer() async {
    final valeur = double.tryParse(_valeurCtrl.text.replaceAll(',', '.'));
    final borne = _lecture?['hors_plage'] as String?;      // "LO" ou "HI" : le lecteur n'a pas donné de chiffre
    if ((valeur == null && borne == null) || _moment == null) return;
    final rep = await http.post(
      Uri.parse('$api/mesures'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'patient_id': patientId,
        if (valeur != null) 'valeur': valeur else 'borne': borne,
        'unite': _lecture?['unite'] ?? uniteProfil,
        'moment': _moment,
        'contexte': _contexte.toList(),
        'corrigee': valeur != null && valeur != _lecture?['valeur'],  // pour mesurer les erreurs de lecture
      }),
    );
    final res = jsonDecode(utf8.decode(rep.bodyBytes)) as Map<String, dynamic>;
    if (!mounted) return;
    final alertes = ((res['alertes'] as List?) ?? []).cast<String>();
    if (res['ok'] != true) {
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(res['message'] as String)));
    } else if (alertes.isEmpty) {
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Mesure enregistrée.')));
    } else {
      // Les alertes sont des textes FIXES venus du serveur : on les affiche tels quels, en grand.
      await showDialog<void>(
        context: context,
        builder: (_) => AlertDialog(
          content: Text(alertes.join('\n\n'), style: const TextStyle(fontSize: 20)),
          actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('OK'))],
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = _lecture;
    final grand = Theme.of(context).textTheme.displaySmall;
    return Scaffold(
      appBar: AppBar(title: const Text('Nouvelle mesure')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          FilledButton.icon(
            onPressed: _enCours ? null : _prendrePhoto,
            icon: const Icon(Icons.photo_camera, size: 32),
            label: Text(_enCours ? 'Lecture…' : 'Photographier mon lecteur'),
          ),
          if (_photo != null && l != null) ...[
            const SizedBox(height: 16),
            Row(children: [
              Expanded(
                child: Image.file(File(_photo!.path), height: 140, fit: BoxFit.cover),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _modifier
                    ? TextField(
                        controller: _valeurCtrl,
                        keyboardType: const TextInputType.numberWithOptions(decimal: true),
                        style: grand,
                        decoration: InputDecoration(suffixText: l['unite'] ?? uniteProfil),
                      )
                    : Text(l['hors_plage'] != null
                        ? '${l['hors_plage']}'   // LO / HI affiché tel quel, jamais un chiffre inventé
                        : '${_fmt(l['valeur'])} ${l['unite'] ?? ''}', style: grand),
              ),
            ]),
            if (l['lisible'] != true)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text('Photo difficile à lire (${l['probleme'] ?? 'raison inconnue'}). '
                    'Reprends la photo ou tape la valeur.'),
              ),
            if (!_valeurOk) ...[
              const SizedBox(height: 12),
              Row(children: [
                Expanded(
                  child: FilledButton(
                    onPressed: () => setState(() => _valeurOk = true),
                    child: const Text("C'est juste"),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: OutlinedButton(
                    onPressed: () => setState(() {
                      _modifier = true;
                      _valeurOk = true;
                    }),
                    child: const Text('Modifier'),
                  ),
                ),
              ]),
            ],
            if (_valeurOk) ...[
              const SizedBox(height: 20),
              const Text('Quand avez-vous mesuré ?'),
              const SizedBox(height: 8),
              Wrap(spacing: 8, runSpacing: 8, children: [
                for (final e in moments.entries)
                  ChoiceChip(
                    label: Text(e.value, style: const TextStyle(fontSize: 18)),
                    selected: _moment == e.key,
                    onSelected: (_) => setState(() => _moment = e.key),
                  ),
              ]),
              if ((_mg ?? 999) < 70 || _lecture?['hors_plage'] == 'LO') ...[
                const SizedBox(height: 20),
                const Text('Cette valeur est basse. Qu\'avez-vous ressenti ?'),
                const SizedBox(height: 8),
                Wrap(spacing: 8, runSpacing: 8, children: [
                  for (final e in const {
                    'tremblements_sueurs': 'Des signes (tremblements, sueurs)',
                    'sans_signe': 'Rien ressenti',
                    'aide_tierce': "J'ai eu besoin d'aide",
                  }.entries)
                    FilterChip(
                      label: Text(e.value, style: const TextStyle(fontSize: 16)),
                      selected: _contexte.contains(e.key),
                      onSelected: (v) => setState(() {
                        v ? _contexte.add(e.key) : _contexte.remove(e.key);
                        // « signes » et « rien ressenti » s'excluent
                        if (v && e.key == 'sans_signe') _contexte.remove('tremblements_sueurs');
                        if (v && e.key == 'tremblements_sueurs') _contexte.remove('sans_signe');
                      }),
                    ),
                ]),
              ],
              const SizedBox(height: 20),
              const Text('Contexte (facultatif)'),
              const SizedBox(height: 8),
              Wrap(spacing: 8, runSpacing: 8, children: [
                for (final e in contextes.entries)
                  FilterChip(
                    label: Text(e.value, style: const TextStyle(fontSize: 16)),
                    selected: _contexte.contains(e.key),
                    onSelected: (v) => setState(
                        () => v ? _contexte.add(e.key) : _contexte.remove(e.key)),
                  ),
                if (_plus)
                  for (final e in contextesPlus.entries)
                    FilterChip(
                      label: Text(e.value, style: const TextStyle(fontSize: 16)),
                      selected: _contexte.contains(e.key),
                      onSelected: (v) => setState(
                          () => v ? _contexte.add(e.key) : _contexte.remove(e.key)),
                    ),
                if (!_plus)
                  ActionChip(
                    label: const Text('Plus…', style: TextStyle(fontSize: 16)),
                    onPressed: () => setState(() => _plus = true),
                  ),
              ]),
              const SizedBox(height: 20),
              FilledButton(
                onPressed: _moment == null ? null : _enregistrer,
                child: const Text('Enregistrer'),
              ),
            ],
          ],
        ],
      ),
    );
  }
}
