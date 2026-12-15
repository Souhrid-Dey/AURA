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
  });

  final Color core;
  final Color halo;
  final Color accent;
  final Color ring;
  final int orbitingCount;

  factory OrbPalette.forState(OrbVisualState state) => switch (state) {
        OrbVisualState.idle => const OrbPalette(
            core: Color(0xFF7C3AED),
            halo: Color(0xFFA855F7),
            accent: AuraTheme.crispWhite,
            ring: AuraTheme.orchidGlow,
            orbitingCount: 0,
          ),
        OrbVisualState.listening => const OrbPalette(
            core: Color(0xFF4F46E5),
            halo: AuraTheme.listeningCyan,
            accent: Color(0xFFECFEFF),
            ring: Color(0xFF818CF8),
            orbitingCount: 0,
          ),
        OrbVisualState.thinking => const OrbPalette(
            core: Color(0xFF6D28D9),
            halo: AuraTheme.orchidGlow,
            accent: Colors.white,
            ring: Color(0xFFA78BFA),
            orbitingCount: 4,
          ),
        OrbVisualState.speaking => const OrbPalette(
            core: Color(0xFF9333EA),
            halo: AuraTheme.speakingMagenta,
            accent: Colors.white,
            ring: Color(0xFFF0ABFC),
            orbitingCount: 0,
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

    // 1. Volumetric holographic outer halo.
    final haloRadius =
        radius * (1.75 + (state == OrbVisualState.listening ? audioLevel * 0.45 : audioLevel * 0.30));
    final haloPaint = Paint()
      ..shader = RadialGradient(
        colors: [
          palette.halo.withValues(alpha: isDarkSurface ? 0.42 : 0.30),
          palette.core.withValues(alpha: isDarkSurface ? 0.16 : 0.12),
          palette.core.withValues(alpha: 0.0),
        ],
        stops: const [0.0, 0.55, 1.0],
      ).createShader(Rect.fromCircle(center: center, radius: haloRadius));
    canvas.drawCircle(center, haloRadius, haloPaint);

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
    _drawOrbitalRing(
      canvas,
      center,
      rx: radius * 1.44,
      ry: radius * 0.48,
      tilt: 0.34 + 0.08 * math.sin(theta),
      strokeWidth: math.max(0.9, dim * 0.011),
      color: palette.ring.withValues(alpha: 0.48),
    );
    _drawOrbitalRing(
      canvas,
      center,
      rx: radius * 1.32,
      ry: radius * 0.42,
      tilt: -0.44 + 0.08 * math.cos(theta),
      strokeWidth: math.max(0.8, dim * 0.009),
      color: palette.accent.withValues(alpha: 0.32),
    );

    // 4. Core obsidian-violet geometric hologram sphere.
    final coreShader = RadialGradient(
      center: const Alignment(-0.28, -0.32),
      radius: 1.05,
      colors: [
        palette.accent.withValues(alpha: 0.92),
        palette.halo.withValues(alpha: 0.90),
        palette.core.withValues(alpha: 0.96),
        AuraTheme.obsidianBg,
      ],
      stops: const [0.0, 0.28, 0.72, 1.0],
    ).createShader(Rect.fromCircle(center: center, radius: radius));
    canvas.drawCircle(center, radius, Paint()..shader = coreShader);

    // Crisp rim outline so small white/purple edges pop in light and dark mode.
    canvas.drawCircle(
      center,
      radius,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = math.max(1.0, dim * 0.014)
        ..color = palette.accent.withValues(alpha: isDarkSurface ? 0.75 : 0.90),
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
        canvas.drawCircle(
          Offset(ox, oy),
          subR * 1.9,
          Paint()..color = palette.halo.withValues(alpha: 0.32),
        );
        canvas.drawCircle(
          Offset(ox, oy),
          subR,
          Paint()..color = palette.accent,
        );
      }
    }

    // 6. Expressive eyes, brows & dynamic mouth waveform when orb is big enough.
    if (dim >= 44) {
      _drawExpressionFace(canvas, center, radius, theta);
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
    double theta,
  ) {
    // Periodic soft blink every ~5.6s cycle
    final blinkWindow = phase > 0.88 && phase < 0.93;
    final eyeHeight = blinkWindow ? radius * 0.025 : radius * 0.15;
    final eyeWidth = radius * 0.12;
    final eyeY = center.dy - radius * 0.10;
    final eyeOffsetX = radius * 0.30;

    final featureColor = palette.accent;
    final featurePaint = Paint()
      ..color = featureColor
      ..style = PaintingStyle.fill;
    final browPaint = Paint()
      ..color = featureColor.withValues(alpha: 0.88)
      ..style = PaintingStyle.stroke
      ..strokeWidth = math.max(1.4, radius * 0.045)
      ..strokeCap = StrokeCap.round;

    // Gaze micro-drift so the personality feels alive cleanly
    final driftX = math.sin(theta) * (radius * 0.04);
    final leftEye = Offset(center.dx - eyeOffsetX + driftX, eyeY);
    final rightEye = Offset(center.dx + eyeOffsetX + driftX, eyeY);

    if (sentiment == Sentiment.excited && !blinkWindow) {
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

    // Vocal harmonic waveform mouth / calm listening curve
    final mouthY = center.dy + radius * 0.27;
    final mouthHalfW = radius * 0.34;
    final wavePaint = Paint()
      ..color = featureColor
      ..style = PaintingStyle.stroke
      ..strokeWidth = math.max(1.5, radius * 0.045)
      ..strokeCap = StrokeCap.round;

    if (state == OrbVisualState.speaking) {
      final path = Path();
      final amp = radius * (0.04 + audioLevel * 0.22);
      const steps = 18;
      for (var i = 0; i <= steps; i++) {
        final t = i / steps;
        final x = (center.dx - mouthHalfW) + (mouthHalfW * 2 * t);
        final envelope = math.sin(t * math.pi);
        final y = mouthY +
            math.sin((t * math.pi * 3.0) + (theta * 4.0)) * amp * envelope;
        if (i == 0) {
          path.moveTo(x, y);
        } else {
          path.lineTo(x, y);
        }
      }
      canvas.drawPath(path, wavePaint);
    } else if (state == OrbVisualState.listening) {
      final amp = radius * (0.04 + audioLevel * 0.12);
      canvas.drawOval(
        Rect.fromCenter(
          center: Offset(center.dx, mouthY),
          width: mouthHalfW * 0.9,
          height: math.max(radius * 0.06, amp * 1.4),
        ),
        wavePaint,
      );
    } else {
      final smileDip = sentiment == Sentiment.excited ? radius * 0.11 : radius * 0.05;
      final mouthPath = Path()
        ..moveTo(center.dx - mouthHalfW * 0.65, mouthY)
        ..quadraticBezierTo(
          center.dx,
          mouthY + smileDip,
          center.dx + mouthHalfW * 0.65,
          mouthY,
        );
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
