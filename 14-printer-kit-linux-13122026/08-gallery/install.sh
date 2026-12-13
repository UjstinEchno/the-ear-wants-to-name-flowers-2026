#!/bin/sh
# The Ear Wants to Name Flowers: install the gallery launcher as a service that starts at every boot.
# Run once from the kit folder:  sh 08-gallery/install.sh   (it asks for your password)
set -e
[ "$(id -u)" = 0 ] || exec sudo sh "$0" "$@"
KIT=$(cd "$(dirname "$0")/.." && pwd)
U=${SUDO_USER:-$(stat -c %U "$KIT")}
PY=$(command -v python3)
echo "kit: $KIT   user: $U   python: $PY"
# The user may write to the printer.
usermod -aG lp "$U"
# The service, with this kit's paths filled in.
sed -e "s|@KIT@|$KIT|g" -e "s|@USER@|$U|g" -e "s|@PY@|$PY|g" "$KIT/08-gallery/ear-printer.service.in" > /etc/systemd/system/ear-printer.service
# The machine never sleeps or suspends, also with the lid closed (takes full effect after a reboot).
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null
mkdir -p /etc/systemd/logind.conf.d
printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\nHandleSuspendKey=ignore\nIdleAction=ignore\n' > /etc/systemd/logind.conf.d/ear-printer.conf
# Start now and at every boot.
systemctl daemon-reload
systemctl enable ear-printer >/dev/null 2>&1
systemctl restart ear-printer
sleep 2
systemctl --no-pager --lines=5 status ear-printer || true
echo
echo "Installed. Switch the printer on and it prints; switch it off and it waits."
echo "Watch it:  journalctl -u ear-printer -f      Stop it:  sudo systemctl stop ear-printer"
