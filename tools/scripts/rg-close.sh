#!/bin/bash
# rg-close.sh: closes the test copy and waits until it is gone
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; powershell -NoProfile -ExecutionPolicy Bypass -File tools/scripts/closecopy.ps1
for i in $(seq 1 20); do powershell -NoProfile -Command "if (Get-Process larp -EA SilentlyContinue | ? { \$_.Path -like '*RealCarBodies*' }) { 'yes' }" | grep -q yes || break; sleep 1; done
