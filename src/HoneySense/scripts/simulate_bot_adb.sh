
#!/usr/bin/env bash
# Simulate a naive bot that taps around (may hit honeypot area)
# Requires: connected/emulated Android device with adb

set -e
for i in $(seq 1 30); do
  x=$((RANDOM % 1000 + 50))
  y=$((RANDOM % 1700 + 50))
  adb shell input tap $x $y
  sleep 0.1
done
echo "Done."
