# sweep.sh <slot> <index>...: fit each item (order.py numbering), drop the car, print wheel centre heights above ground
S=tools/scripts/say.sh; I=($(python tools/scripts/order.py $1)); s=$1; shift
for k in "$@"; do WAIT=3 bash $S "probe probe.dll fit $s ${I[$k]}" "probe probe.dll drop" >/dev/null
 WAIT=1 bash $S "probe probe.dll height" info | awk -v k=$k '/ground/{g=$NF;z=$4} /^wheel/{printf "%s %.3f ",$1,$NF-g} END{print "| item",k,"car",z-g}'; done
