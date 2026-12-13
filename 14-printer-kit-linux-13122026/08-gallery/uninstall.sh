#!/bin/sh
# The Ear Wants to Name Flowers: remove the gallery service and give the machine its sleep back.
set -e
[ "$(id -u)" = 0 ] || exec sudo sh "$0" "$@"
systemctl disable --now ear-printer 2>/dev/null || true
rm -f /etc/systemd/system/ear-printer.service /etc/systemd/logind.conf.d/ear-printer.conf
systemctl unmask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null
systemctl daemon-reload
echo "Removed. The kit folder, logs and archive are untouched."
