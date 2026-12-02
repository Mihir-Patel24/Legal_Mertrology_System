import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/common_widgets.dart';
import '../../../core/widgets/feature_widgets.dart';
import '../../../models/ocr_result.dart';

/// STEP 3 — OCR result review: every extracted field is editable.
///
/// Inspector corrects OCR errors, fills missing declarations, and confirms
/// the information before compliance analysis continues.
class OcrReviewStep extends StatefulWidget {
  const OcrReviewStep({
    super.key,
    required this.ocrResult,
    required this.onConfirmed,
    required this.onBack,
  });

  final OcrResult? ocrResult;
  final ValueChanged<OcrResult> onConfirmed;
  final VoidCallback onBack;

  @override
  State<OcrReviewStep> createState() => _OcrReviewStepState();
}

class _OcrReviewStepState extends State<OcrReviewStep> {
  late List<ExtractedField> _workingFields;
  late Map<String, TextEditingController> _controllers;
  late Set<String> _corrected;
  late Set<String> _removed;
  FontCalibrationResult? _fontCalibration;
  bool _isBlownOrMolded = false;

  static const _pdpBandsList = [
    {'key': 'band_1', 'label': '<= 50 cm²', 'normal': 1.0, 'molded': 2.0},
    {'key': 'band_2', 'label': '50 to 100 cm²', 'normal': 1.5, 'molded': 3.0},
    {'key': 'band_3', 'label': '100 to 500 cm² (Default)', 'normal': 2.5, 'molded': 4.0},
    {'key': 'band_4', 'label': '500 to 2500 cm²', 'normal': 4.0, 'molded': 6.0},
    {'key': 'band_5', 'label': '> 2500 cm²', 'normal': 6.0, 'molded': 6.0},
  ];

  @override
  void initState() {
    super.initState();
    _fontCalibration = widget.ocrResult?.fontCalibration;
    _initControllers();
  }

  @override
  void didUpdateWidget(covariant OcrReviewStep oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.ocrResult != widget.ocrResult) {
      _fontCalibration = widget.ocrResult?.fontCalibration;
      _initControllers();
    }
  }

  void _initControllers() {
    final fields = widget.ocrResult?.fields ?? const <ExtractedField>[];
    final seenKeys = <String>{};
    _workingFields = [];
    for (final f in fields) {
      if (seenKeys.add(f.key)) {
        _workingFields.add(f);
      }
    }
    _controllers = {
      for (final f in _workingFields)
        f.key: TextEditingController(text: f.isMissing ? '' : f.value),
    };
    _corrected = {};
    _removed = {};
  }

  void _onPdpBandChanged(String newBandKey) {
    if (_fontCalibration == null) return;
    final band = _pdpBandsList.firstWhere(
      (b) => b['key'] == newBandKey,
      orElse: () => _pdpBandsList[2],
    );
    final reqH = _isBlownOrMolded
        ? (band['molded'] as num).toDouble()
        : (band['normal'] as num).toDouble();
    final borderMin = reqH * (1.0 - 0.125);
    final measuredH = _fontCalibration!.criticalHeightMm;

    String newStatus = _fontCalibration!.status;
    bool isViol = false;
    bool isBorder = false;
    String newSummary = _fontCalibration!.summary;

    if (measuredH != null && _fontCalibration!.calibrated && !_fontCalibration!.isTiltRejected) {
      if (measuredH >= reqH) {
        newStatus = 'compliant';
        newSummary = 'Compliant: Critical declaration text height is ${measuredH.toStringAsFixed(2)} mm (requires >= ${reqH.toStringAsFixed(1)} mm for PDP ${band['label']}).';
      } else if (measuredH >= borderMin) {
        newStatus = 'borderline';
        isBorder = true;
        newSummary = 'Borderline: Critical declaration text height is ${measuredH.toStringAsFixed(2)} mm, which is within 12.5% margin of statutory minimum ${reqH.toStringAsFixed(1)} mm. Officer physical verification recommended.';
      } else {
        newStatus = 'violation';
        isViol = true;
        newSummary = 'Font Size Violation: Critical declaration text height is ${measuredH.toStringAsFixed(2)} mm, below statutory minimum ${reqH.toStringAsFixed(1)} mm under Rule 7 Table-I.';
      }
    }

    setState(() {
      _fontCalibration = _fontCalibration!.copyWith(
        pdpBand: newBandKey,
        pdpBandLabel: band['label'] as String,
        requiredHeightMm: reqH,
        borderlineThresholdMm: borderMin,
        status: newStatus,
        isViolation: isViol,
        isBorderline: isBorder,
        summary: newSummary,
      );
    });
  }

  void _onBlownOrMoldedToggled(bool value) {
    setState(() {
      _isBlownOrMolded = value;
    });
    if (_fontCalibration != null) {
      _onPdpBandChanged(_fontCalibration!.pdpBand);
    }
  }

  @override
  void dispose() {
    for (final c in _controllers.values) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final result = widget.ocrResult;
    if (result == null) {
      return const ErrorView(message: 'No OCR result available. Go back and retry analysis.');
    }
    final fields = _workingFields.where((f) => !_removed.contains(f.key)).toList();

    return Column(
      children: [
        Expanded(
          child: ListView(
            padding: const EdgeInsets.all(AppSpacing.lg),
            children: [
              const AiAssistanceBanner(
                message:
                    'AI/OCR EXTRACTED — VERIFY BEFORE PROCEEDING. Every field '
                    'below is editable. Correct any recognition errors before '
                    'confirming.',
              ),
              const SizedBox(height: AppSpacing.lg),

              // Font-Size Compliance Card (Rule 7 Table-I)
              if (_fontCalibration != null)
                _FontSizeComplianceCard(
                  calibration: _fontCalibration!,
                  isBlownOrMolded: _isBlownOrMolded,
                  onPdpBandChanged: _onPdpBandChanged,
                  onBlownOrMoldedToggled: _onBlownOrMoldedToggled,
                ),

              // Raw text preview
              if (result.rawTextPreview != null)
                Container(
                  padding: const EdgeInsets.all(AppSpacing.md),
                  decoration: BoxDecoration(
                    color: AppColors.surfaceVariant,
                    borderRadius: BorderRadius.circular(AppRadius.md),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'RAW OCR TEXT',
                        style: TextStyle(
                          fontSize: 10.5,
                          fontWeight: FontWeight.w800,
                          letterSpacing: 0.6,
                          color: AppColors.textHint,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        result.rawTextPreview!,
                        style: const TextStyle(
                          fontSize: 12.5,
                          fontFamily: 'monospace',
                          color: AppColors.textSecondary,
                        ),
                      ),
                    ],
                  ),
                ),
              const SizedBox(height: AppSpacing.xl),

              ...fields.map((field) => _FieldEditor(
                    field: field,
                    controller: _controllers.putIfAbsent(
                      field.key,
                      () => TextEditingController(text: field.isMissing ? '' : field.value),
                    ),
                    isCorrected: _corrected.contains(field.key),
                    onCorrected: () =>
                        setState(() => _corrected.add(field.key)),
                    onRemove: () =>
                        setState(() => _removed.add(field.key)),
                  )),

              // Add missing field
              const SizedBox(height: AppSpacing.md),
              _AddFieldButton(onAdd: (field) {
                setState(() {
                  if (!_workingFields.any((f) => f.key == field.key)) {
                    _workingFields.add(field);
                  }
                  _controllers[field.key] =
                      TextEditingController(text: field.value);
                  _removed.remove(field.key);
                  _corrected.add(field.key);
                });
              }),
              const SizedBox(height: AppSpacing.xl),
            ],
          ),
        ),
        BottomActionBar(
          children: [
            Expanded(
              child: PrimaryButton(
                label: 'Confirm Information',
                icon: Icons.verified_outlined,
                onPressed: () {
                  final baseResult = widget.ocrResult;
                  if (baseResult != null) {
                    final updatedFields = _workingFields
                        .where((f) => !_removed.contains(f.key))
                        .map((f) {
                      final text = _controllers[f.key]?.text.trim() ?? '';
                      final wasCorrected = _corrected.contains(f.key);
                      return f.copyWith(
                        value: text,
                        isMissing: text.isEmpty,
                        isCorrected: wasCorrected,
                        confidence: wasCorrected ? 1.0 : f.confidence,
                      );
                    }).toList();

                    final updatedResult = baseResult.copyWith(
                      fields: updatedFields,
                      fontCalibration: _fontCalibration,
                    );

                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(
                        content: Text(
                          'Extracted information verified by inspector',
                        ),
                      ),
                    );
                    widget.onConfirmed(updatedResult);
                  }
                },
              ),
            ),
          ],
        ),
      ],
    );
  }
}

class _FieldEditor extends StatelessWidget {
  const _FieldEditor({
    required this.field,
    required this.controller,
    required this.isCorrected,
    required this.onCorrected,
    required this.onRemove,
  });

  final ExtractedField field;
  final TextEditingController controller;
  final bool isCorrected;
  final VoidCallback onCorrected;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    final lowConfidence = field.confidence > 0 && field.confidence < 0.75;
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  field.label,
                  style: const TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textSecondary,
                  ),
                ),
              ),
              if (field.isMissing)
                const StatusChip(
                  label: 'MISSING',
                  color: AppColors.warning,
                  showDot: false,
                )
              else if (isCorrected)
                const StatusChip(
                  label: 'CORRECTED',
                  color: AppColors.secondary,
                  showDot: false,
                )
              else if (field.confidence > 0)
                AIConfidenceIndicator(confidence: field.confidence),
              if (lowConfidence) ...[
                const SizedBox(width: 4),
                const Icon(Icons.warning_amber_outlined,
                    size: 16, color: AppColors.warning),
              ],
            ],
          ),
          const SizedBox(height: 6),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: TextField(
                  controller: controller,
                  onChanged: (_) => onCorrected(),
                  decoration: InputDecoration(
                    hintText: field.isMissing
                        ? 'Not detected — enter manually'
                        : 'Enter ${field.label.toLowerCase()}',
                    isDense: true,
                  ),
                ),
              ),
              IconButton(
                tooltip: 'Remove incorrect field',
                icon: const Icon(Icons.delete_outline,
                    size: 20, color: AppColors.textHint),
                onPressed: onRemove,
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _AddFieldButton extends StatelessWidget {
  const _AddFieldButton({required this.onAdd});

  final ValueChanged<ExtractedField> onAdd;

  static const _knownFields = [
    ExtractedField(key: OcrFieldKeys.genericName, label: 'Generic Name (Rule 6(1)(b))', value: '', confidence: 0),
    ExtractedField(key: OcrFieldKeys.packer, label: 'Packer', value: '', confidence: 0),
    ExtractedField(key: OcrFieldKeys.importer, label: 'Importer', value: '', confidence: 0),
    ExtractedField(key: OcrFieldKeys.fssaiLicense, label: 'FSSAI License No (Food Safety)', value: '', confidence: 0),
    ExtractedField(key: OcrFieldKeys.unitSalePrice, label: 'Unit Sale Price (Rule 6(11))', value: '', confidence: 0),
    ExtractedField(key: OcrFieldKeys.batchOrLot, label: 'Batch / Lot Number (Rule 6(1)(d))', value: '', confidence: 0),
    ExtractedField(key: OcrFieldKeys.expiryOrUseBy, label: 'Expiry / Best Before (Rule 6(1)(da))', value: '', confidence: 0),
    ExtractedField(key: OcrFieldKeys.countryOfOrigin, label: 'Country of Origin (Rule 6(1)(aa))', value: '', confidence: 0),
    ExtractedField(key: OcrFieldKeys.other, label: 'Other Statutory Declaration', value: '', confidence: 0),
  ];

  @override
  Widget build(BuildContext context) {
    final available = _knownFields
        .where((f) => f.key != OcrFieldKeys.other || true)
        .toList();
    return SecondaryButton(
      label: 'Add Missing Field',
      icon: Icons.add_circle_outline,
      onPressed: () async {
        final selected = await showDialog<ExtractedField>(
          context: context,
          builder: (context) => SimpleDialog(
            title: const Text('Add field'),
            children: available
                .map(
                  (f) => SimpleDialogOption(
                    onPressed: () => Navigator.pop(context, f),
                    child: Text(f.label),
                  ),
                )
                .toList(),
          ),
        );
        if (selected != null) onAdd(selected);
      },
    );
  }
}

class _FontSizeComplianceCard extends StatelessWidget {
  const _FontSizeComplianceCard({
    required this.calibration,
    required this.isBlownOrMolded,
    required this.onPdpBandChanged,
    required this.onBlownOrMoldedToggled,
  });

  final FontCalibrationResult calibration;
  final bool isBlownOrMolded;
  final ValueChanged<String> onPdpBandChanged;
  final ValueChanged<bool> onBlownOrMoldedToggled;

  static const _pdpBands = [
    {'key': 'band_1', 'label': '<= 50 cm² (Min: 1.0 mm)'},
    {'key': 'band_2', 'label': '50 to 100 cm² (Min: 1.5 mm)'},
    {'key': 'band_3', 'label': '100 to 500 cm² (Default, Min: 2.5 mm)'},
    {'key': 'band_4', 'label': '500 to 2500 cm² (Min: 4.0 mm)'},
    {'key': 'band_5', 'label': '> 2500 cm² (Min: 6.0 mm)'},
  ];

  @override
  Widget build(BuildContext context) {
    final status = calibration.status;
    final (cardColor, borderColor, statusLabel, statusColor, statusIcon) = switch (status) {
      'compliant' => (
        AppColors.secondaryContainer.withValues(alpha: 0.35),
        AppColors.secondary,
        'RULE 7 COMPLIANT',
        AppColors.secondary,
        Icons.check_circle_rounded,
      ),
      'borderline' => (
        const Color(0xFFFEF3C7),
        const Color(0xFFD97706),
        'BORDERLINE (VERIFY)',
        const Color(0xFFD97706),
        Icons.warning_amber_rounded,
      ),
      'violation' => (
        AppColors.errorContainer.withValues(alpha: 0.35),
        AppColors.error,
        'STATUTORY VIOLATION',
        AppColors.error,
        Icons.cancel_rounded,
      ),
      'tilt_rejected' => (
        const Color(0xFFFFEDD5),
        const Color(0xFFEA580C),
        'RETAKE: TILT > 26°',
        const Color(0xFFEA580C),
        Icons.screen_rotation_rounded,
      ),
      _ => (
        AppColors.surfaceVariant,
        AppColors.outlineVariant,
        'NOT CALIBRATED',
        AppColors.textHint,
        Icons.toll_outlined,
      ),
    };

    return Container(
      margin: const EdgeInsets.only(bottom: AppSpacing.xl),
      padding: const EdgeInsets.all(AppSpacing.md + 2),
      decoration: BoxDecoration(
        color: cardColor,
        borderRadius: BorderRadius.circular(AppRadius.lg),
        border: Border.all(color: borderColor, width: 1.5),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(statusIcon, color: statusColor, size: 22),
              const SizedBox(width: AppSpacing.sm),
              const Expanded(
                child: Text(
                  'Font-Size Calibration (Rule 7 Table-I)',
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 13.5,
                    fontWeight: FontWeight.w800,
                    color: AppColors.textPrimary,
                  ),
                ),
              ),
              const SizedBox(width: AppSpacing.xs),
              StatusChip(
                label: statusLabel,
                color: statusColor,
                showDot: false,
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.sm),
          Text(
            calibration.summary,
            style: const TextStyle(
              fontSize: 12.5,
              height: 1.35,
              color: AppColors.textSecondary,
            ),
          ),
          if (calibration.calibrated && !calibration.isTiltRejected) ...[
            const SizedBox(height: AppSpacing.md),
            // Metrics row (fully responsive with Expanded items)
            Container(
              padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 8),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(AppRadius.md),
                border: Border.all(color: AppColors.outlineVariant),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: _MetricItem(
                      label: 'Measured',
                      value: calibration.criticalHeightMm != null
                          ? '${calibration.criticalHeightMm!.toStringAsFixed(2)} mm'
                          : '—',
                      isHighlight: true,
                      highlightColor: statusColor,
                    ),
                  ),
                  Container(width: 1, height: 28, color: AppColors.outlineVariant),
                  Expanded(
                    child: _MetricItem(
                      label: 'Rule 7 Min',
                      value: calibration.requiredHeightMm != null
                          ? '${calibration.requiredHeightMm!.toStringAsFixed(1)} mm'
                          : '—',
                    ),
                  ),
                  Container(width: 1, height: 28, color: AppColors.outlineVariant),
                  Expanded(
                    child: _MetricItem(
                      label: 'Tilt',
                      value: calibration.tiltAngleDegrees != null
                          ? '${calibration.tiltAngleDegrees!.toStringAsFixed(1)}°'
                          : 'Flat',
                    ),
                  ),
                  Container(width: 1, height: 28, color: AppColors.outlineVariant),
                  Expanded(
                    child: _MetricItem(
                      label: 'Scale',
                      value: calibration.pixelsPerMm != null
                          ? '${calibration.pixelsPerMm!.toStringAsFixed(1)} px/mm'
                          : '—',
                    ),
                  ),
                ],
              ),
            ),
            if (calibration.criticalText != null && calibration.criticalText!.isNotEmpty) ...[
              const SizedBox(height: 8),
              Text(
                'Critical declaration sampled: "${calibration.criticalText}"',
                style: const TextStyle(
                  fontSize: 11,
                  fontStyle: FontStyle.italic,
                  color: AppColors.textSecondary,
                ),
              ),
            ],
          ],
          const SizedBox(height: AppSpacing.md),
          // Interactive Controls (stacked vertically for responsive mobile layouts)
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'PDP AREA BAND (RULE 7 TABLE-I)',
                style: TextStyle(
                  fontSize: 10,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 0.5,
                  color: AppColors.textHint,
                ),
              ),
              const SizedBox(height: 4),
              DropdownButtonFormField<String>(
                initialValue: calibration.pdpBand,
                isExpanded: true,
                decoration: const InputDecoration(
                  isDense: true,
                  contentPadding: EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                ),
                style: const TextStyle(fontSize: 12, color: AppColors.textPrimary),
                items: _pdpBands.map((band) {
                  return DropdownMenuItem<String>(
                    value: band['key'],
                    child: Text(
                      band['label']!,
                      style: const TextStyle(fontSize: 12),
                      overflow: TextOverflow.ellipsis,
                    ),
                  );
                }).toList(),
                onChanged: (val) {
                  if (val != null) onPdpBandChanged(val);
                },
              ),
              const SizedBox(height: AppSpacing.sm),
              InkWell(
                onTap: () => onBlownOrMoldedToggled(!isBlownOrMolded),
                borderRadius: BorderRadius.circular(AppRadius.sm),
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                  decoration: BoxDecoration(
                    color: isBlownOrMolded ? AppColors.primaryContainer : AppColors.surface,
                    borderRadius: BorderRadius.circular(AppRadius.sm),
                    border: Border.all(
                      color: isBlownOrMolded ? AppColors.primary : AppColors.outlineVariant,
                    ),
                  ),
                  child: Row(
                    children: [
                      Icon(
                        isBlownOrMolded ? Icons.check_box : Icons.check_box_outline_blank,
                        size: 18,
                        color: isBlownOrMolded ? AppColors.primary : AppColors.textHint,
                      ),
                      const SizedBox(width: 8),
                      const Expanded(
                        child: Text(
                          'Blown / Formed / Molded / Perforated Container',
                          style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600),
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                      if (isBlownOrMolded) ...[
                        const SizedBox(width: 4),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                          decoration: BoxDecoration(
                            color: AppColors.primary.withValues(alpha: 0.15),
                            borderRadius: BorderRadius.circular(4),
                          ),
                          child: const Text(
                            'Table-I Col 3',
                            style: TextStyle(
                              fontSize: 9.5,
                              fontWeight: FontWeight.w700,
                              color: AppColors.primary,
                            ),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _MetricItem extends StatelessWidget {
  const _MetricItem({
    required this.label,
    required this.value,
    this.isHighlight = false,
    this.highlightColor,
  });

  final String label;
  final String value;
  final bool isHighlight;
  final Color? highlightColor;

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        FittedBox(
          fit: BoxFit.scaleDown,
          child: Text(
            value,
            style: TextStyle(
              fontSize: isHighlight ? 13.5 : 12,
              fontWeight: isHighlight ? FontWeight.w900 : FontWeight.w700,
              color: isHighlight && highlightColor != null ? highlightColor : AppColors.textPrimary,
            ),
          ),
        ),
        const SizedBox(height: 2),
        FittedBox(
          fit: BoxFit.scaleDown,
          child: Text(
            label,
            style: const TextStyle(
              fontSize: 9.5,
              fontWeight: FontWeight.w600,
              color: AppColors.textHint,
            ),
          ),
        ),
      ],
    );
  }
}
