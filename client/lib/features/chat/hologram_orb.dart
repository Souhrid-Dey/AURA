import 'dart:math' as math;

import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/theme/aura_theme.dart';
import 'package:material_ui/material_ui.dart';

/// Color and orbital configuration per [OrbVisualState].
class OrbPalette {
  const OrbPalette({
    required this.core,
    required this.halo,
    required this.accent,
    required this.ring,
    required this.orbitingCount,
    this.rainbowColors = pastelRainbowStops,
  });

  /// Canonical 6-stop 2D pastel rainbow gradient shared with AURA's app icons.
  static const List<Color> pastelRainbowStops = [
    Color(0xFFFFB3D9), // Pastel Rose
    Color(0xFFFFCBA4), // Pastel Peach
    Color(0xFFFFF0A8), // Pastel Butter
    Color(0xFFB8F2C6), // Pastel Mint
    Color(0xFFA8E6FF), // Pastel Sky
    Color(0xFFCFAFFF), // Pastel Lavender
    Color(0xFFFFB3D9), // Wrap seamlessly
  ];

  final Color core;
  final Color halo;
  final Color accent;
  final Color ring;
  final int orbitingCount;
  final List<Color> rainbowColors;

  factory OrbPalette.forState(OrbVisualState state) => switch (state) {
        OrbVisualState.idle => const OrbPalette(
            core: Color(0xFFCFAFFF),
            halo: Color(0xFFFFB3D9),
            accent: Colors.white,
            ring: Color(0xFFA8E6FF),
            orbitingCount: 0,
            rainbowColors: pastelRainbowStops,
          ),
        OrbVisualState.listening => const OrbPalette(
            core: Color(0xFF4F46E5),
            halo: AuraTheme.listeningCyan,
            accent: Color(0xFFECFEFF),
            ring: Color(0xFFB8F2C6),
            orbitingCount: 0,
            rainbowColors: [
              Color(0xFFA8E6FF),
              Color(0xFFB8F2C6),
              Color(0xFFC7D2FE),
              Color(0xFF818CF8),
              Color(0xFFA8E6FF),
            ],
          ),
        OrbVisualState.thinking => const OrbPalette(
            core: Color(0xFF8B5CF6),
            halo: Color(0xFFCFAFFF),
            accent: Colors.white,
            ring: Color(0xFFFFF0A8),
            orbitingCount: 4,
            rainbowColors: pastelRainbowStops,
          ),
        OrbVisualState.speaking => const OrbPalette(
            core: Color(0xFFFFB3D9),
            halo: Color(0xFFFFCBA4),
            accent: Colors.white,
            ring: Color(0xFFA8E6FF),
            orbitingCount: 0,
            rainbowColors: pastelRainbowStops,
          ),
      };
}

/// 2D geometric holographic personality orb with perpetual floating motion,
/// thinking orbital satellites, sentiment expressions, and live RMS waveform mouth.
class AuraHologramOrb extends StatefulWidget {
  const AuraHologramOrb({
    super.key,
    required this.state,
    this.sentiment = Sentiment.neutral,
    this.audioLevel = 0.0,
    this.size = 180.0,
    this.transitionDuration = const Duration(milliseconds: 400),
  });

  final OrbVisualState state;
  final Sentiment sentiment;
  final double audioLevel;
  final double size;
  final Duration transitionDuration;

  @override
  State<AuraHologramOrb> createState() => _AuraHologramOrbState();
}

class _AuraHologramOrbState extends State<AuraHologramOrb>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ambientCtrl;
  double _smoothedAudio = 0.0;
  double _targetAudio = 0.0;

  @override
  void initState() {
    super.initState();
    _targetAudio = widget.audioLevel.clamp(0.0, 1.0).toDouble();
    _smoothedAudio = _targetAudio;
    _ambientCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 5600),
    )..addListener(_onTick);
    _ambientCtrl.repeat();
  }

  @override
  void didUpdateWidget(covariant AuraHologramOrb oldWidget) {
    super.didUpdateWidget(oldWidget);
    _targetAudio = widget.audioLevel.clamp(0.0, 1.0).toDouble();
  }

  void _onTick() {
    final alpha = _targetAudio > _smoothedAudio ? 0.45 : 0.16;
    _smoothedAudio = _smoothedAudio + (_targetAudio - _smoothedAudio) * alpha;
  }

  @override
  void dispose() {
    _ambientCtrl.removeListener(_onTick);
    _ambientCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final palette = OrbPalette.forState(widget.state);
    return AnimatedContainer(
      duration: widget.transitionDuration,
      curve: Curves.easeOutCubic,
      width: widget.size,
      height: widget.size,
      child: RepaintBoundary(
        child: AnimatedBuilder(
          animation: _ambientCtrl,
          builder: (context, _) {
            return CustomPaint(
              size: Size.square(widget.size),
              painter: AuraHologramPainter(
                phase: _ambientCtrl.value,
                state: widget.state,
                sentiment: widget.sentiment,
                audioLevel: _smoothedAudio,
                palette: palette,
                isDarkSurface:
                    Theme.of(context).brightness == Brightness.dark,
              ),
            );
          },
        ),
      ),
    );
  }
}

class AuraHologramPainter extends CustomPainter {
  const AuraHologramPainter({
    required this.phase,
    required this.state,
    required this.sentiment,
    required this.audioLevel,
    required this.palette,
    this.isDarkSurface = true,
  });

  final double phase;
  final OrbVisualState state;
  final Sentiment sentiment;
  final double audioLevel;
  final OrbPalette palette;
  final bool isDarkSurface;

  @override
  void paint(Canvas canvas, Size size) {
    final dim = math.min(size.width, size.height);
    if (dim <= 0) return;

    final tau = math.pi * 2.0;
    final theta = phase * tau;
    final hoverAmplitude = dim * (dim < 48 ? 0.055 : 0.032);
    final floatY = math.sin(theta * (state == OrbVisualState.thinking ? 1.5 : 1.0)) *
        hoverAmplitude;
    final breath = 1.0 +
        0.025 * math.sin(theta * 2.0) +
        (state == OrbVisualState.speaking || state == OrbVisualState.listening
            ? audioLevel * 0.09
            : 0.0);

    final center = Offset(size.width / 2, (size.height / 2) + floatY);
    final radius = (dim * 0.30) * breath;

    // 1. Volumetric pastel rainbow holographic outer halo (shader-only, zero CPU blur).
    final haloRadius =
        radius * (1.72 + (state == OrbVisualState.listening ? audioLevel * 0.45 : audioLevel * 0.30));
    final haloPaint = Paint()
      ..shader = RadialGradient(
        colors: [
          palette.halo.withValues(alpha: isDarkSurface ? 0.36 : 0.24),
          palette.ring.withValues(alpha: isDarkSurface ? 0.16 : 0.12),
          palette.core.withValues(alpha: 0.0),
        ],
        stops: const [0.0, 0.56, 1.0],
      ).createShader(Rect.fromCircle(center: center, radius: haloRadius));
    canvas.drawCircle(center, haloRadius, haloPaint);

    // Subtle 360-degree pastel rainbow corona ring immediately outside sphere.
    final coronaShader = SweepGradient(
      colors: palette.rainbowColors,
      transform: GradientRotation(theta * 0.35),
    ).createShader(Rect.fromCircle(center: center, radius: radius * 1.24));
    canvas.drawCircle(
      center,
      radius * 1.18,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = radius * 0.34
        ..shader = coronaShader
        ..color = Colors.white.withValues(alpha: isDarkSurface ? 0.24 : 0.18),
    );

    // 2. Listening / Speaking geometric resonance pulse ring.
    if (state == OrbVisualState.listening || state == OrbVisualState.speaking) {
      final pulsePhase = (phase * 2.0) % 1.0;
      final pulseR = radius * (1.15 + pulsePhase * 0.52 + audioLevel * 0.18);
      final ringAlpha = (1.0 - pulsePhase) * (0.45 + audioLevel * 0.35);
      canvas.drawCircle(
        center,
        pulseR,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = math.max(1.0, dim * 0.012)
          ..color = palette.halo.withValues(alpha: ringAlpha.clamp(0.0, 0.85)),
      );
    }

    // 3. Two tilted rotating orbital wireframe ellipses.
    if (dim >= 26) {
      _drawOrbitalRing(
        canvas,
        center,
        rx: radius * 1.44,
        ry: radius * 0.48,
        tilt: 0.34 + 0.08 * math.sin(theta),
        strokeWidth: math.max(0.9, dim * 0.014),
        color: palette.ring.withValues(alpha: 0.52),
      );
      _drawOrbitalRing(
        canvas,
        center,
        rx: radius * 1.32,
        ry: radius * 0.42,
        tilt: -0.44 + 0.08 * math.cos(theta),
        strokeWidth: math.max(0.8, dim * 0.011),
        color: palette.accent.withValues(alpha: 0.36),
      );
    }

    // 4. Core 2D pastel-rainbow luminous orb fill (rotated linear gradient avoids center pinch).
    final orbBounds = Rect.fromCircle(center: center, radius: radius);
    final gradAngle = theta * 0.28;
    final rainbowFill = LinearGradient(
      begin: Alignment(
        -0.85 * math.cos(gradAngle),
        -0.85 * math.sin(gradAngle) - 0.35,
      ),
      end: Alignment(
        0.85 * math.cos(gradAngle),
        0.85 * math.sin(gradAngle) + 0.35,
      ),
      colors: palette.rainbowColors.take(6).toList(),
    ).createShader(orbBounds);
    canvas.drawCircle(center, radius, Paint()..shader = rainbowFill);

    final sheenOverlay = RadialGradient(
      center: const Alignment(-0.28, -0.32),
      radius: 1.05,
      colors: [
        Colors.white.withValues(alpha: 0.30),
        Colors.white.withValues(alpha: 0.04),
        AuraTheme.obsidianBg.withValues(alpha: 0.16),
      ],
      stops: const [0.0, 0.55, 1.0],
    ).createShader(orbBounds);
    canvas.drawCircle(center, radius, Paint()..shader = sheenOverlay);

    // Crisp white-tinted outer rim stroke keeps clarity on both obsidian and light themes.
    canvas.drawCircle(
      center,
      radius,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = math.max(1.0, dim * 0.018)
        ..color = palette.accent.withValues(alpha: isDarkSurface ? 0.82 : 0.92),
    );

    // Subtle geometric meridian lines clipped inside core.
    if (dim >= 42) {
      canvas.save();
      canvas.clipPath(
        Path()..addOval(Rect.fromCircle(center: center, radius: radius)),
      );
      final scanPaint = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = math.max(0.7, dim * 0.006)
        ..color = Colors.white.withValues(alpha: 0.14);
      final merW = (radius * 0.65) * math.cos(theta).abs().clamp(0.22, 1.0);
      canvas.drawOval(
        Rect.fromCenter(center: center, width: merW * 2, height: radius * 2),
        scanPaint,
      );
      canvas.drawLine(
        Offset(center.dx - radius, center.dy + radius * 0.18),
        Offset(center.dx + radius, center.dy + radius * 0.18),
        scanPaint,
      );
      canvas.restore();
    }

    // 5. Orbiting sub-orbs during Thinking state.
    if (palette.orbitingCount > 0) {
      for (var i = 0; i < palette.orbitingCount; i++) {
        final angle = (theta * 2.0) + (i * tau / palette.orbitingCount);
        final ox = center.dx + math.cos(angle) * (radius * 1.40);
        final oy = center.dy + math.sin(angle) * (radius * 0.56);
        final subR = math.max(1.8, radius * 0.11);
        final nodeColor =
            OrbPalette.pastelRainbowStops[i % OrbPalette.pastelRainbowStops.length];
        canvas.drawCircle(
          Offset(ox, oy),
          subR * 1.9,
          Paint()..color = nodeColor.withValues(alpha: 0.36),
        );
        canvas.drawCircle(
          Offset(ox, oy),
          subR,
          Paint()..color = nodeColor,
        );
      }
    }

    // 6. Expressive eyes, brows & dynamic mouth waveform (simplified cleanly on micro orbs >= 24 px).
    if (dim >= 24) {
      _drawExpressionFace(
        canvas,
        center,
        radius,
        theta,
        detailed: dim >= 44,
      );
    }
  }

  void _drawOrbitalRing(
    Canvas canvas,
    Offset center, {
    required double rx,
    required double ry,
    required double tilt,
    required double strokeWidth,
    required Color color,
  }) {
    canvas.save();
    canvas.translate(center.dx, center.dy);
    canvas.rotate(tilt);
    canvas.drawOval(
      Rect.fromCenter(center: Offset.zero, width: rx * 2, height: ry * 2),
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = strokeWidth
        ..color = color,
    );
    canvas.restore();
  }

  void _drawExpressionFace(
    Canvas canvas,
    Offset center,
    double radius,
    double theta, {
    required bool detailed,
  }) {
    // Periodic soft blink every ~5.6s cycle
    final blinkWindow = detailed && phase > 0.88 && phase < 0.93;
    final eyeHeight = blinkWindow ? radius * 0.025 : radius * 0.20;
    final eyeWidth = radius * 0.13;
    final eyeY = center.dy - radius * 0.10;
    final eyeOffsetX = radius * 0.30;

    final featureColor = palette.accent;
    final shadowPaint = Paint()
      ..color = const Color(0x581C1238)
      ..style = PaintingStyle.fill;
    final featurePaint = Paint()
      ..color = featureColor
      ..style = PaintingStyle.fill;
    final browPaint = Paint()
      ..color = featureColor.withValues(alpha: 0.92)
      ..style = PaintingStyle.stroke
      ..strokeWidth = math.max(1.4, radius * 0.05)
      ..strokeCap = StrokeCap.round;

    // Gaze micro-drift so the personality feels alive cleanly
    final driftX = detailed ? math.sin(theta) * (radius * 0.04) : 0.0;
    final leftEye = Offset(center.dx - eyeOffsetX + driftX, eyeY);
    final rightEye = Offset(center.dx + eyeOffsetX + driftX, eyeY);

    if (detailed && sentiment == Sentiment.excited && !blinkWindow) {
      // Upward happy crescent eye arcs
      for (final eye in [leftEye, rightEye]) {
        final arc = Path()
          ..moveTo(eye.dx - eyeWidth * 0.7, eye.dy + eyeHeight * 0.2)
          ..quadraticBezierTo(
            eye.dx,
            eye.dy - eyeHeight * 1.1,
            eye.dx + eyeWidth * 0.7,
            eye.dy + eyeHeight * 0.2,
          );
        canvas.drawPath(arc, browPaint);
      }
    } else {
      for (final eye in [leftEye, rightEye]) {
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromCenter(
              center: eye,
              width: eyeWidth * 1.45,
              height: eyeHeight * 1.25,
            ),
            Radius.circular(eyeWidth),
          ),
          shadowPaint,
        );
        canvas.drawRRect(
          RRect.fromRectAndRadius(
            Rect.fromCenter(
              center: eye,
              width: eyeWidth * 1.2,
              height: eyeHeight,
            ),
            Radius.circular(eyeWidth),
          ),
          featurePaint,
        );
      }
    }

    // Subtle geometric eyebrows keyed to detected sentiment
    if (detailed) {
      switch (sentiment) {
        case Sentiment.frustrated:
          canvas.drawLine(
            Offset(leftEye.dx - eyeWidth * 0.6, leftEye.dy - radius * 0.17),
            Offset(leftEye.dx + eyeWidth * 0.6, leftEye.dy - radius * 0.12),
            browPaint,
          );
          canvas.drawLine(
            Offset(rightEye.dx - eyeWidth * 0.6, rightEye.dy - radius * 0.12),
            Offset(rightEye.dx + eyeWidth * 0.6, rightEye.dy - radius * 0.17),
            browPaint,
          );
        case Sentiment.stressed:
          canvas.drawLine(
            Offset(leftEye.dx - eyeWidth * 0.6, leftEye.dy - radius * 0.14),
            Offset(leftEye.dx + eyeWidth * 0.6, leftEye.dy - radius * 0.19),
            browPaint,
          );
          canvas.drawLine(
            Offset(rightEye.dx - eyeWidth * 0.6, rightEye.dy - radius * 0.19),
            Offset(rightEye.dx + eyeWidth * 0.6, rightEye.dy - radius * 0.14),
            browPaint,
          );
        case Sentiment.neutral:
        case Sentiment.excited:
          break;
      }
    }

    // Vocal harmonic waveform mouth / calm listening curve with contrast backing
    final mouthY = center.dy + radius * 0.27;
    final mouthHalfW = radius * 0.35;
    final strokeW = math.max(1.4, radius * (detailed ? 0.055 : 0.095));
    final waveShadowPaint = Paint()
      ..color = const Color(0x581C1238)
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeW * 1.45
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final wavePaint = Paint()
      ..color = featureColor
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeW
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    if (state == OrbVisualState.speaking || !detailed) {
      final path = Path();
      final amp = state == OrbVisualState.speaking
          ? radius * (0.06 + audioLevel * 0.22)
          : radius * 0.08;
      const steps = 18;
      for (var i = 0; i <= steps; i++) {
        final t = i / steps;
        final x = (center.dx - mouthHalfW) + (mouthHalfW * 2 * t);
        final envelope = math.sin(t * math.pi);
        final phaseShift = state == OrbVisualState.speaking ? theta * 4.0 : 0.0;
        final y = mouthY +
            math.sin((t * math.pi * 3.0) + phaseShift) * amp * envelope;
        if (i == 0) {
          path.moveTo(x, y);
        } else {
          path.lineTo(x, y);
        }
      }
      canvas.drawPath(path, waveShadowPaint);
      canvas.drawPath(path, wavePaint);
    } else if (state == OrbVisualState.listening) {
      final amp = radius * (0.04 + audioLevel * 0.12);
      final ovalRect = Rect.fromCenter(
        center: Offset(center.dx, mouthY),
        width: mouthHalfW * 0.9,
        height: math.max(radius * 0.06, amp * 1.4),
      );
      canvas.drawOval(ovalRect, waveShadowPaint);
      canvas.drawOval(ovalRect, wavePaint);
    } else {
      final smileDip = sentiment == Sentiment.excited ? radius * 0.11 : radius * 0.06;
      final mouthPath = Path()
        ..moveTo(center.dx - mouthHalfW * 0.65, mouthY)
        ..quadraticBezierTo(
          center.dx,
          mouthY + smileDip,
          center.dx + mouthHalfW * 0.65,
          mouthY,
        );
      canvas.drawPath(mouthPath, waveShadowPaint);
      canvas.drawPath(mouthPath, wavePaint);
    }
  }

  @override
  bool shouldRepaint(covariant AuraHologramPainter oldDelegate) =>
      oldDelegate.phase != phase ||
      oldDelegate.state != state ||
      oldDelegate.sentiment != sentiment ||
      oldDelegate.audioLevel != audioLevel ||
      oldDelegate.palette != palette ||
      oldDelegate.isDarkSurface != isDarkSurface;
}
