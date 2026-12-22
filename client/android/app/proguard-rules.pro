# Keep Flutter engine, JNI plugins, ONNX Runtime, Sherpa-ONNX, Record, and SecureStorage classes intact under R8.
-keep class io.flutter.app.** { *; }
-keep class io.flutter.plugin.** { *; }
-keep class io.flutter.util.** { *; }
-keep class io.flutter.view.** { *; }
-keep class io.flutter.embedding.** { *; }

-keep class com.k2fsa.sherpa.onnx.** { *; }
-keep class com.masicai.flutteronnxruntime.** { *; }
-keep class ai.onnxruntime.** { *; }
-keep class com.microsoft.onnxruntime.** { *; }
-keep class com.it_nomads.fluttersecurestorage.** { *; }
-keep class com.llfbandit.record.** { *; }
-keep class com.baseflow.permissionhandler.** { *; }

-keepattributes Signature,InnerClasses,EnclosingMethod,*Annotation*
-dontwarn java.lang.invoke.StringConcatFactory
-dontwarn com.google.android.play.core.**
