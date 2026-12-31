# table.sh <slot> <from> <to> <step>: fit each item and print the wheels the game then uses
S=tools/scripts/say.sh; I=($(python tools/scripts/order.py $1))
for ((k=$2;k<=$3;k+=${4:-1})); do WAIT=1 bash $S "probe probe.dll fit $1 ${I[$k]}" >/dev/null; WAIT=1 bash $S "probe probe.dll wheel $k" | grep "^wheel"; done
