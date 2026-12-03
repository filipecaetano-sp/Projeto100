#!/usr/bin/env bash
set -euo pipefail
mkdir -p visual-evidence
apk=$(find apk -name '*.apk' -print -quit)
testapk=$(find android-test -name '*.apk' -print -quit)
test -n "$apk" && test -n "$testapk"
adb install -r "$apk"
adb install -r "$testapk"
adb shell settings put global window_animation_scale 1
adb shell settings put global transition_animation_scale 1
adb shell settings put global animator_duration_scale 1
adb shell am start -W -n br.projeto100.app/.MainActivity
dump(){
  adb shell uiautomator dump /sdcard/projeto100-ui.xml >/dev/null
  adb pull /sdcard/projeto100-ui.xml visual-evidence/tree.xml >/dev/null
}
for i in $(seq 1 35); do
  if dump && grep -q 'PREMIUM • 0.13.0' visual-evidence/tree.xml && grep -q '155,0 kg' visual-evidence/tree.xml; then break; fi
  sleep 2
done
dump
grep -q 'PREMIUM • 0.13.0' visual-evidence/tree.xml
grep -q '155,0 kg' visual-evidence/tree.xml
adb exec-out screencap -p > visual-evidence/01-inicio.png
tap_label(){
  dump
  local coords
  coords=$(python3 - "$1" <<'PY'
import sys,re,xml.etree.ElementTree as ET
root=ET.parse('visual-evidence/tree.xml')
for node in root.iter('node'):
    if node.get('text')==sys.argv[1] or node.get('content-desc')==sys.argv[1]:
        nums=list(map(int,re.findall(r'\d+',node.get('bounds',''))))
        if len(nums)==4:
            print((nums[0]+nums[2])//2,(nums[1]+nums[3])//2)
            break
else: raise SystemExit("Tab label not visible: "+sys.argv[1])
PY
)
  adb shell input tap $coords
  sleep 2
}
tap_label "Evolução"
adb exec-out screencap -p > visual-evidence/02-evolucao.png
tap_label "Estratégia"
adb exec-out screencap -p > visual-evidence/03-estrategia.png
tap_label "Metas"
adb exec-out screencap -p > visual-evidence/04-metas.png
adb shell am force-stop br.projeto100.app
adb shell pm clear br.projeto100.app
adb shell am instrument -w -r -e class br.projeto100.app.NavigationTest,br.projeto100.app.RepositoryTest br.projeto100.app.test/androidx.test.runner.AndroidJUnitRunner | tee visual-evidence/instrumentation.txt
grep -Eq 'OK \([0-9]+ tests?\)' visual-evidence/instrumentation.txt
! grep -q 'FAILURES!!!' visual-evidence/instrumentation.txt
