#!/usr/bin/env bash
set -euo pipefail
version="${EXPECTED_VERSION:?EXPECTED_VERSION must match the APK build}"
mkdir -p visual-evidence
trap 'adb logcat -d -t 500 -s AndroidRuntime Projeto100 > visual-evidence/logcat.txt 2>&1 || true; adb exec-out screencap -p > visual-evidence/final-screen.png || true' EXIT
apk=$(find apk -name '*.apk' -print -quit)
testapk=$(find android-test -name '*.apk' -print -quit)
test -n "$apk" && test -n "$testapk"
adb install -r "$apk"
adb install -r "$testapk"
adb shell pm grant br.projeto100.app android.permission.POST_NOTIFICATIONS
adb shell dumpsys package br.projeto100.app > visual-evidence/package.txt
grep -F "versionName=$version" visual-evidence/package.txt
# Execute instrumentation before visual smoke tests, independently of the launcher.
adb shell am force-stop br.projeto100.app
adb shell pm clear br.projeto100.app
adb shell pm grant br.projeto100.app android.permission.POST_NOTIFICATIONS
instrument_status=0
if ! adb shell am instrument -w -r br.projeto100.app.test/androidx.test.runner.AndroidJUnitRunner | tee visual-evidence/instrumentation.txt; then
  instrument_status=1
fi
if ! grep -Eq 'OK \([0-9]+ tests?\)' visual-evidence/instrumentation.txt || grep -Eq 'FAILURES!!!|INSTRUMENTATION_FAILED|Process crashed|INSTRUMENTATION_ABORTED' visual-evidence/instrumentation.txt; then
  instrument_status=1
fi
echo "Instrumented test result: $instrument_status"
adb shell am force-stop br.projeto100.app
adb shell pm clear br.projeto100.app
adb shell pm grant br.projeto100.app android.permission.POST_NOTIFICATIONS
adb shell settings put global window_animation_scale 1
adb shell settings put global transition_animation_scale 1
adb shell settings put global animator_duration_scale 1
adb shell am start -W -n br.projeto100.app/.MainActivity
dump(){
  adb shell rm -f /sdcard/projeto100-ui.xml
  adb shell uiautomator dump /sdcard/projeto100-ui.xml >/dev/null
  adb pull /sdcard/projeto100-ui.xml visual-evidence/tree.xml >/dev/null
}
ready=0
for i in $(seq 1 25); do
  if dump; then
    if grep -Fq "PREMIUM • $version" visual-evidence/tree.xml && grep -Fq '155,0 kg' visual-evidence/tree.xml; then ready=1; break; fi
    if grep -Fq "Pixel Launcher isn" visual-evidence/tree.xml; then
      echo "Infraestrutura: ANR do Pixel Launcher, preservando evidência e relançando o app."
      cp visual-evidence/tree.xml "visual-evidence/launcher-anr-$i.xml"
      adb shell am force-stop com.google.android.apps.nexuslauncher
      adb shell am start -W -n br.projeto100.app/.MainActivity
    fi
  fi
  sleep 2
done
if [[ -f visual-evidence/tree.xml ]]; then cp visual-evidence/tree.xml visual-evidence/01-inicio.xml; fi
adb exec-out screencap -p > visual-evidence/01-inicio.png
if [[ "$ready" != 1 ]]; then
  echo "Falha: cabeçalho $version ou peso inicial de 155 kg não encontrado"
  exit 1
fi
tap_label(){
  dump
  local coords
  coords=$(python3 - "$1" <<'PY'
import sys,re,xml.etree.ElementTree as ET
for node in ET.parse('visual-evidence/tree.xml').iter('node'):
    if node.get('text')==sys.argv[1] or node.get('content-desc')==sys.argv[1]:
        nums=list(map(int,re.findall(r'\d+',node.get('bounds',''))))
        if len(nums)==4 and nums[2]>nums[0] and nums[3]>nums[1]:
            print((nums[0]+nums[2])//2,(nums[1]+nums[3])//2)
            break
else: raise SystemExit("Tab not visible: "+sys.argv[1])
PY
)
  adb shell input tap $coords
  sleep 2
}
for pair in 'Evolução:02-evolucao' 'Estratégia:03-estrategia' 'Metas:04-metas'; do
  label=$(echo "$pair" | cut -d: -f1); file=$(echo "$pair" | cut -d: -f2)
  tap_label "$label"
  dump
  cp visual-evidence/tree.xml "visual-evidence/$file.xml"
  adb exec-out screencap -p > "visual-evidence/$file.png"
done
# Preserve a failed instrumentation result even if the visual smoke test passed.
exit "$instrument_status"
