#!/usr/bin/env bash
# Compile SmegMirror SANS Gradle, directement avec le SDK Android : aapt2 + javac + d8 + zipalign + apksigner.
# Produit ./app-debug.apk (signé avec ./debug.keystore, créé au premier lancement).
#
# Prérequis : JDK (javac, keytool, jar) dans le PATH ; SDK Android avec build-tools et une plateforme.
# Variables facultatives : ANDROID_HOME (défaut %LOCALAPPDATA%/Android/Sdk ou ~/Android/Sdk),
#                          BUILD_TOOLS (défaut : la plus récente), PLATFORM (défaut : android-35).
# Usage (Git Bash sous Windows ou Linux) :  ./build_sdk.sh
set -euo pipefail
cd "$(dirname "$0")"

SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
if [ -z "$SDK" ]; then
  if [ -n "${LOCALAPPDATA:-}" ]; then SDK="$LOCALAPPDATA/Android/Sdk"; else SDK="$HOME/Android/Sdk"; fi
fi
BT_VER="${BUILD_TOOLS:-$(ls "$SDK/build-tools" | sort -V | tail -1)}"
BT="$SDK/build-tools/$BT_VER"
PLAT="${PLATFORM:-android-35}"
JAR="$SDK/platforms/$PLAT/android.jar"
EXE=""; BAT=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=".exe"; BAT=".bat";; esac
[ -f "$JAR" ] || { echo "android.jar introuvable : $JAR" >&2; exit 1; }
echo "SDK=$SDK  build-tools=$BT_VER  plateforme=$PLAT"

rm -rf build && mkdir -p build/classes build/dex

# 1) Manifeste : le package est injecté ici (AGP 8 l'interdit dans le source, il vient de build.gradle).
sed 's#<manifest #<manifest package="fr.smeg.mirror" android:versionCode="1" android:versionName="1.0" #' \
  src/main/AndroidManifest.xml > build/AndroidManifest.xml
"$BT/aapt2$EXE" compile --dir src/main/res -o build/res.zip
"$BT/aapt2$EXE" link -o build/base.apk -I "$JAR" --manifest build/AndroidManifest.xml \
  --min-sdk-version 24 --target-sdk-version 35 build/res.zip

# 2) Bibliothèques Shizuku (AAR de Maven Central, Apache 2.0, dans libs/) : on n'en garde que
#    classes.jar ; leurs manifestes (permission API_V23, provider, meta-data) sont recopiés à la
#    main dans src/main/AndroidManifest.xml. Aucune ressource dans ces AAR.
mkdir -p build/libs
LIBS=""
for aar in libs/*.aar; do
  n=$(basename "$aar" .aar)
  (cd build/libs && jar -xf "../../$aar" classes.jar && mv classes.jar "$n.jar")
  LIBS="$LIBS build/libs/$n.jar"
done
SEP=":"; [ -n "$EXE" ] && SEP=";"
CP=$(echo $LIBS | tr ' ' "$SEP")

# 3) Java -> .class (Java 8, contre android.jar + Shizuku)
javac -nowarn -Xlint:-options -encoding UTF-8 -source 8 -target 8 -bootclasspath "$JAR" -classpath "$CP" \
  -d build/classes $(find src/main/java -name '*.java')

# 4) .class + bibliothèques -> classes.dex (les annotations androidx absentes sont sans effet)
"$BT/d8$BAT" --release --min-api 24 --lib "$JAR" --output build/dex $(find build/classes -name '*.class') $LIBS

# 5) APK non signé : base (manifeste) + classes.dex, sans compression (-0), puis alignement
cp build/base.apk build/unsigned.apk
(cd build/dex && jar -u0f ../unsigned.apk classes.dex)
"$BT/zipalign$EXE" -p -f 4 build/unsigned.apk build/aligned.apk

# 6) Signature (clé de débogage locale, sans valeur ; à conserver pour pouvoir mettre à jour l'appli)
if [ ! -f debug.keystore ]; then
  keytool -genkeypair -keystore debug.keystore -storepass android -keypass android \
    -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug,O=Android,C=US"
fi
"$BT/apksigner$BAT" sign --ks debug.keystore --ks-pass pass:android --key-pass pass:android \
  --out app-debug.apk build/aligned.apk
"$BT/apksigner$BAT" verify --print-certs app-debug.apk | head -3
ls -l app-debug.apk
