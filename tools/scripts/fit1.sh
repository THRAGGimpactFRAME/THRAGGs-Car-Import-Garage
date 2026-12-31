# fit1.sh name:number ... : put items on and wait until they are drawn
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; WAIT=${WAIT:-3} bash tools/scripts/say.sh "$(python tools/scripts/fit.py "$@")" | tail -1 | cut -c1-120
